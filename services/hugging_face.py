import io
import asyncio
from PIL import Image
from transformers import pipeline, AutoImageProcessor

#ЗАВАНТАЖЕННЯ МОДЕЛІ В ПАМ'ЯТЬ
print("[Local AI] Ініціалізація локальної моделі ViT...")

classifier = pipeline(
    "image-classification", 
    model="dima806/skin_types_image_detection"
)
print("[Local AI] Модель успішно завантажена в пам'ять!")

def _analyze_sync(image_bytes: bytes) -> dict:
    """Синхронна функція, яка виконує самі математичні обчислення нейромережі"""
    #відкриття фото і конвертування в RGB (уникаємо помилок з PNG альфа-каналом)
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    
    #класифікація
    predictions = classifier(image)
    
    #юереться найбільш вірогідний результат
    top = predictions[0]
    label = top["label"].lower()
    confidence = top["score"]

    #ЛОГІКА ІНТЕРПРЕТАЦІЇ
    skin_type = "Нормальна"
    if confidence > 0.65:
        if "Жирна" in label:
            skin_type = "Жирна"
        elif "Суха" in label:
            skin_type = "Суха"
    else:
        #Якщо модель не впевнена (50/50) - шкіра комбінована
        skin_type = "Комбінована" 

    #ФОРМУВАННЯ РЕКОМЕНДАЦІЙ
    concerns = []
    if skin_type == "Жирна":
        concerns.extend(["Схильність до блиску", "Можливі розширені пори"])
    elif skin_type == "Суха":
        concerns.extend(["Потребує зволоження", "Схильність до лущення"])
    elif skin_type == "Комбінована":
        concerns.extend(["Мішана T-зона", "Нормальна шкіра на щоках"])
        
    if confidence < 0.55:
        concerns.append("Низька впевненість ШІ (спробуйте краще освітлення)")

    return {
        "skin_type": skin_type,
        "concerns": concerns,
        "confidence": round(confidence, 2),
        "source": "local_ai_model",
    }

async def analyze_photo(image_bytes: bytes) -> dict | None:
    """Асинхронна обгортка для FastAPI"""
    #Перевірка на порожній файл та ліміт розміру (15 МБ)
    if not image_bytes or len(image_bytes) > 15 * 1024 * 1024:
        print("[Local AI] Фото занадто велике або порожнє")
        return None

    print(f"[Local AI] Аналізуємо фото ({len(image_bytes)} байт) локальною моделлю...")
    
    try:
        #запуск важких обчислень нейромережі в окремому потоці, 
        #щоб не блокувати сервер для інших користувачів
        result = await asyncio.to_thread(_analyze_sync, image_bytes)
        
        print(f"[Local AI Успіх] Результат: {result['skin_type']} (Впевненість: {result['confidence']})")
        return result
        
    except Exception as e:
        print(f"[Local AI Помилка] Щось пішло не так під час аналізу: {e}")
        return None