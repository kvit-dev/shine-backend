import httpx
import base64
import os
from dotenv import load_dotenv

load_dotenv()
OCR_KEY = os.getenv("OCR_SPACE_KEY", "helloworld").strip()

async def extract_text(image_bytes: bytes) -> str:

    if not image_bytes:
        return ""

    # Перетворюємо байти в base64 з потрібним префіксом
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    base64_image = f"data:image/jpeg;base64,{b64}"

# Видаляємо apikey звідси
    payload = {
        "base64Image":       base64_image,
        "language":          "eng",
        "isOverlayRequired": "false",
        "detectOrientation": "true",
        "scale":             "true",
        "OCREngine":         "2",   
    }

    # Додаємо ключ у заголовки
    headers = {
        "apikey": OCR_KEY
    }

    async with httpx.AsyncClient(timeout=30) as client:
        try:
            # Передаємо headers у запит
            resp = await client.post(
                "https://api.ocr.space/parse/image",
                headers=headers,
                data=payload,
            )

            print(f"[OCR] HTTP статус: {resp.status_code}")

            if resp.status_code != 200:
                print(f"[OCR] Помилка HTTP: {resp.text[:300]}")
                return ""

            data = resp.json()
            print(f"[OCR] Відповідь: {data}")

            if data.get("IsErroredOnProcessing"):
                errors = data.get("ErrorMessage", [])
                print(f"[OCR] Помилка обробки: {errors}")
                return ""

            parsed = data.get("ParsedResults", [])
            if not parsed:
                print("[OCR] ParsedResults порожній")
                return ""

            text = parsed[0].get("ParsedText", "").strip()
            print(f"[OCR] Розпізнано {len(text)} символів")
            return text

        except Exception as e:
            print(f"[OCR] Виняток: {e}")
            return ""