from fastapi import APIRouter, HTTPException, Depends, UploadFile, File
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from jose import jwt, JWTError
from datetime import datetime, timedelta
from dotenv import load_dotenv
import hashlib
import os
import shutil
import uuid
from pathlib import Path
from db import fetch_one, execute

load_dotenv()
router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer()

SECRET = os.getenv("JWT_SECRET", "change_me")
ALGO = os.getenv("JWT_ALGORITHM", "HS256")
EXPIRE_H = int(os.getenv("JWT_EXPIRE_HOURS", 72))

#директорія для аватарок при старті
UPLOAD_DIR = Path("uploads/avatars")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(plain: str, hashed: str) -> bool:
    return hash_password(plain) == hashed

class RegisterIn(BaseModel):
    name:     str
    email:    EmailStr
    password: str

class LoginIn(BaseModel):
    email:    EmailStr
    password: str

class ProfileUpdate(BaseModel):
    name: str

def make_token(user_id: int) -> str:
    exp = datetime.utcnow() + timedelta(hours=EXPIRE_H)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET, ALGO)

def get_current_user(
    creds: HTTPAuthorizationCredentials = Depends(security)
) -> dict:
    try:
        payload = jwt.decode(creds.credentials, SECRET, algorithms=[ALGO])
        user = fetch_one(
            'SELECT * FROM "User" WHERE user_id = %s',
            (int(payload["sub"]),)
        )
        if not user:
            raise HTTPException(401, "User not found")
        return user
    except JWTError:
        raise HTTPException(401, "Invalid token")

@router.post("/register")
def register(body: RegisterIn):
    print(f"[REGISTER] Спроба: {body.email}")
    try:
        existing = fetch_one(
            'SELECT user_id FROM "User" WHERE email=%s', (body.email,)
        )
        if existing:
            raise HTTPException(400, "Email already registered")

        hashed = hash_password(body.password)
        uid = execute(
            'INSERT INTO "User" (name, email, password_hash)'
            ' VALUES (%s, %s, %s) RETURNING user_id',
            (body.name, body.email, hashed),
            returning=True
        )
        user = fetch_one(
            'SELECT user_id, name, email, skin_type, avatar_url FROM "User" WHERE user_id=%s',
            (uid,)
        )
        return {"token": make_token(uid), "user": user}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"DB error: {str(e)}")

@router.post("/login")
def login(body: LoginIn):
    print(f"[LOGIN] Спроба: {body.email}")
    try:
        user = fetch_one('SELECT * FROM "User" WHERE email=%s', (body.email,))
        if not user:
            raise HTTPException(401, "User not found")

        ok = verify_password(body.password, user["password_hash"])
        if not ok:
            raise HTTPException(401, "Wrong password")

        execute(
            'UPDATE "User" SET last_login=NOW() WHERE user_id=%s',
            (user["user_id"],)
        )
        safe = {k: v for k, v in user.items() if k != "password_hash"}
        return {"token": make_token(user["user_id"]), "user": safe}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"DB error: {str(e)}")

@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {k: v for k, v in user.items() if k != "password_hash"}

#Редагування імені
@router.put("/me")
def update_profile(body: ProfileUpdate, user: dict = Depends(get_current_user)):
    execute('UPDATE "User" SET name=%s WHERE user_id=%s', (body.name, user["user_id"]))
    return {"status": "success", "name": body.name}

#Завантаження аватарки
@router.post("/avatar")
async def upload_avatar(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    try:
        #унікальне ім'я файлу, щоб уникнути перезапису
        ext = file.filename.split('.')[-1] if '.' in file.filename else 'jpg'
        unique_filename = f"{user['user_id']}_{uuid.uuid4().hex[:8]}.{ext}"
        filepath = UPLOAD_DIR / unique_filename

        #файли зберігаються на диску, а не в пам'яті, щоб не перевантажувати RAM
        with filepath.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        #Формуємо URL, за яким фронтенд зможе дістати картинку
        avatar_url = f"/uploads/avatars/{unique_filename}"

        #оновлення посилання в базі даних
        execute('UPDATE "User" SET avatar_url=%s WHERE user_id=%s', (avatar_url, user["user_id"]))

        return {"status": "success", "avatar_url": avatar_url}
    except Exception as e:
        print(f"[AVATAR UPLOAD ERROR]: {e}")
        raise HTTPException(500, "Could not save avatar")

@router.patch("/skin")
def update_skin(body: dict, user: dict = Depends(get_current_user)):
    execute(
        'UPDATE "User" SET skin_type=%s, skin_features=%s WHERE user_id=%s',
        (body.get("skin_type"), body.get("skin_features"), user["user_id"])
    )
    return {"ok": True}