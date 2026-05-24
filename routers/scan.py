from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from routers.auth import get_current_user
from services import ocr, dermalytics, open_beauty
from db import fetch_one, execute
import json
import base64

router = APIRouter(prefix="/scan", tags=["scan"])

class BarcodeIn(BaseModel):
    barcode: str

class OcrIn(BaseModel):
    image_base64: str

class AnalyzeIn(BaseModel):
    ingredients_raw: str
    product_name:    str | None = None
    product_brand:   str | None = None
    barcode:         str | None = None
    scan_type:       str = "manual"  
 
class AltIn(BaseModel):
    category:          str
    avoid_ingredients: list[str]

@router.post("/barcode")
async def barcode_lookup(body: BarcodeIn, user=Depends(get_current_user)):
    product = await open_beauty.get_by_barcode(body.barcode)
    if not product:
        raise HTTPException(404, "Продукт не знайдено у базі Open Beauty Facts")
    return product

@router.post("/ocr")
async def ocr_scan(body: OcrIn, user=Depends(get_current_user)):
    print(f"[OCR endpoint] Отримано base64 довжиною: {len(body.image_base64)}")

    # Декодуємо base64 → байти
    try:
        # Прибираємо data URL prefix якщо є
        b64_clean = body.image_base64
        if "," in b64_clean:
            b64_clean = b64_clean.split(",", 1)[1]

        image_bytes = base64.b64decode(b64_clean)
        print(f"[OCR endpoint] Розмір зображення: {len(image_bytes)} байт")
    except Exception as e:
        print(f"[OCR endpoint] Помилка декодування base64: {e}")
        raise HTTPException(400, "Невірний формат base64")

    if len(image_bytes) == 0:
        raise HTTPException(400, "Порожнє зображення")

    # Відправляємо на розпізнавання
    text = await ocr.extract_text(image_bytes)

    # Повертаємо 200 навіть якщо текст порожній
    # Фронтенд сам покаже повідомлення і дасть редагувати
    return {
        "text":    text,
        "success": bool(text.strip()),
    }

@router.post("/analyze")
async def analyze(body: AnalyzeIn, user=Depends(get_current_user)):
    
    inci_list   = dermalytics.parse_inci(body.ingredients_raw)
    skin_type   = user.get("skin_type") or "normal"
    ingredients = await dermalytics.analyze(inci_list, skin_type)
    score_data  = dermalytics.score(ingredients, skin_type)

    product_id = None
    if body.barcode:
        row = fetch_one('SELECT product_id FROM "Product" WHERE barcode=%s', (body.barcode,))
        if row:
            product_id = row["product_id"]
        else:
            product_id = execute(
                'INSERT INTO "Product" (name, brand, barcode)'
                ' VALUES (%s, %s, %s) RETURNING product_id',
                (body.product_name or "Невідомий засіб",
                 body.product_brand, body.barcode),
                returning=True
            )
    elif body.product_name:
        product_id = execute(
            'INSERT INTO "Product" (name, brand) VALUES (%s, %s) RETURNING product_id',
            (body.product_name, body.product_brand),
            returning=True
        )

    for ing in ingredients:
        name = ing.get("inci_name") or ing.get("name", "")
        if not name:
            continue
        execute(
            'INSERT INTO "Ingredient"'
            ' (name, function, risks, source, severity,'
            '  comedogenicity, irritancy, is_allergen, good_for, bad_for)'
            ' VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)'
            ' ON CONFLICT (name) DO NOTHING',
            (name,
             ", ".join(ing.get("functions", [])) or ing.get("function", ""),
             ing.get("risks", ""), "Dermalytics",
             ing.get("severity"), ing.get("comedogenicity"),
             ing.get("irritancy"), ing.get("is_allergen", False),
             ing.get("good_for", []), ing.get("bad_for", []))
        )

    analysis_id = execute(
        'INSERT INTO "Analysis"'
        ' (user_id, product_id, type_of_analysis, result_status, result_details)'
        ' VALUES (%s, %s, %s::analysistype, %s, %s) RETURNING analysis_id',
        (user["user_id"], product_id, "ingredient_scan",
         score_data["status"],
         json.dumps({
             "score": score_data["score"], 
             "total": len(ingredients),
             "scan_type": body.scan_type  
         })),
        returning=True
    )

    return {
        "analysis_id": analysis_id,
        "ingredients": ingredients,
        "score":       score_data,
        "inci_list":   inci_list,
    }

@router.post("/alternatives")
async def alternatives(body: AltIn, user=Depends(get_current_user)):
    results = await open_beauty.find_alternatives(body.category, body.avoid_ingredients)
    return {"alternatives": results}