from fastapi import FastAPI, HTTPException, Request, Response, Header, Depends
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
import uuid
import time
import re
from itsdangerous import Signer, BadSignature

app = FastAPI()

# ===== 3.1 =====
class UserCreate(BaseModel):
    name: str
    email: EmailStr
    age: Optional[int] = Field(None, gt=0)
    is_subscribed: Optional[bool] = False


@app.post("/create_user")
def create_user(user: UserCreate):
    return user
# ===== 3.2 =====

products = [
    {"product_id": 123, "name": "Smartphone", "category": "Electronics", "price": 599.99},
    {"product_id": 456, "name": "Phone Case", "category": "Accessories", "price": 19.99},
    {"product_id": 789, "name": "Iphone", "category": "Electronics", "price": 1299.99},
    {"product_id": 101, "name": "Headphones", "category": "Accessories", "price": 99.99},
    {"product_id": 202, "name": "Smartwatch", "category": "Electronics", "price": 299.99}
]


@app.get("/product/{product_id}")
def get_product(product_id: int):
    for product in products:
        if product["product_id"] == product_id:
            return product
    raise HTTPException(status_code=404, detail="Product not found")


@app.get("/products/search")
def search_products(keyword: str, category: Optional[str] = None, limit: int = 10):
    result = []

    for product in products:
        if keyword.lower() in product["name"].lower():
            if category is None or product["category"] == category:
                result.append(product)

    return result[:limit]
# ===== 5.1 / 5.2 =====

fake_user = {
    "username": "user123",
    "password": "password123"
}

sessions = {}  # хранение сессий


class LoginData(BaseModel):
    username: str
    password: str


@app.post("/login")
def login(data: LoginData, response: Response):
    if data.username == fake_user["username"] and data.password == fake_user["password"]:
        session_token = str(uuid.uuid4())
        sessions[session_token] = data.username

        response.set_cookie(
            key="session_token",
            value=session_token,
            httponly=True,
            max_age=300
        )
        return {"message": "Logged in"}

    raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/user")
def get_user(session_token: Optional[str] = None):
    if not session_token or session_token not in sessions:
        raise HTTPException(status_code=401, detail="Unauthorized")

    return {"username": sessions[session_token]}
# ===== подпись =====

SECRET_KEY = "supersecret"
signer = Signer(SECRET_KEY)


@app.post("/login_signed")
def login_signed(data: LoginData, response: Response):
    if data.username == fake_user["username"] and data.password == fake_user["password"]:
        user_id = str(uuid.uuid4())
        signed = signer.sign(user_id.encode()).decode()

        response.set_cookie("session_token", signed, httponly=True)
        return {"message": "Logged in (signed)"}

    raise HTTPException(status_code=401, detail="Unauthorized")


@app.get("/profile")
def profile(session_token: Optional[str] = None):
    try:
        user_id = signer.unsign(session_token).decode()
        return {"user_id": user_id}
    except:
        raise HTTPException(status_code=401, detail="Unauthorized")
    # ===== 5.3 =====

session_data = {}  # token -> last_activity


@app.post("/login_session")
def login_session(response: Response):
    user_id = str(uuid.uuid4())
    timestamp = int(time.time())

    token = f"{user_id}.{timestamp}"
    signed = signer.sign(token.encode()).decode()

    session_data[user_id] = timestamp

    response.set_cookie("session_token", signed, httponly=True, max_age=300)
    return {"message": "Session started"}


@app.get("/profile_session")
def profile_session(response: Response, session_token: Optional[str] = None):
    try:
        unsigned = signer.unsign(session_token).decode()
        user_id, timestamp = unsigned.split(".")
        timestamp = int(timestamp)

        now = int(time.time())
        diff = now - timestamp

        if diff > 300:
            raise HTTPException(status_code=401, detail="Session expired")

        # обновление
        if 180 <= diff < 300:
            new_timestamp = now
            new_token = f"{user_id}.{new_timestamp}"
            signed = signer.sign(new_token.encode()).decode()

            response.set_cookie("session_token", signed, httponly=True, max_age=300)

        return {"user_id": user_id}

    except BadSignature:
        raise HTTPException(status_code=401, detail="Invalid session")
# ===== 5.4 =====

@app.get("/headers")
def get_headers(request: Request):
    user_agent = request.headers.get("user-agent")
    accept_language = request.headers.get("accept-language")

    if not user_agent or not accept_language:
        raise HTTPException(status_code=400, detail="Missing headers")

    return {
        "User-Agent": user_agent,
        "Accept-Language": accept_language
    }
# ===== 5.5 =====

class CommonHeaders(BaseModel):
    user_agent: str = Field(..., alias="user-agent")
    accept_language: str = Field(..., alias="accept-language")


def validate_language(lang: str):
    pattern = r"^[a-zA-Z-]+(,[a-zA-Z-]+;q=\d\.\d)*$"
    if not re.match(pattern, lang):
        raise HTTPException(status_code=400, detail="Invalid Accept-Language")


@app.get("/headers2")
def headers2(user_agent: str = Header(...), accept_language: str = Header(...)):
    validate_language(accept_language)
    return {
        "User-Agent": user_agent,
        "Accept-Language": accept_language
    }


@app.get("/info")
def info(response: Response, user_agent: str = Header(...), accept_language: str = Header(...)):
    validate_language(accept_language)

    response.headers["X-Server-Time"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    return {
        "message": "Добро пожаловать! Ваши заголовки успешно обработаны.",
        "headers": {
            "User-Agent": user_agent,
            "Accept-Language": accept_language
        }
    }