from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from pydantic import BaseModel
from routers.auth import get_current_user
from services import hugging_face
from db import execute, fetch_all
import json

router = APIRouter(prefix="/skin", tags=["skin"])

class QuizIn(BaseModel):
    oily_evening: bool = False
    shiny_t:      bool = False
    pores:        bool = False
    tight:        bool = False
    flaking:      bool = False
    redness_new:  bool = False
    fragrance:    bool = False
    acne:         bool = False
    pigmentation: bool = False
    redness:      bool = False
    wrinkles:     bool = False

def analyze_quiz(answers: dict) -> dict:
    oily = sum([
        answers.get("oily_evening", False),
        answers.get("shiny_t",      False),
        answers.get("pores",        False),
    ])
    dry = sum([
        answers.get("tight",   False),
        answers.get("flaking", False),
    ])
    sensitive = sum([
        answers.get("redness_new", False),
        answers.get("fragrance",   False),
    ])

    if oily >= 2 and dry >= 1: skin_type = "combination"
    elif oily >= 2: skin_type = "oily"
    elif dry >= 1: skin_type = "dry"
    elif sensitive >= 2: skin_type = "sensitive"
    else: skin_type = "normal"

    concerns = []
    if answers.get("acne"): concerns.append("Акне")
    if answers.get("redness") or answers.get("redness_new"): concerns.append("Почервоніння")
    if answers.get("pigmentation"): concerns.append("Пігментація")
    if answers.get("wrinkles"): concerns.append("Зморшки")

    return {"skin_type": skin_type, "concerns": concerns, "source": "quiz"}

@router.post("/quiz")
async def quiz(body: QuizIn, user=Depends(get_current_user)):
    result = analyze_quiz(body.dict())
    _save(user["user_id"], result)
    return result

@router.post("/photo")
async def photo(
    file: UploadFile = File(...),
    user=Depends(get_current_user)
):
    image_bytes = await file.read()
    # ВИПРАВЛЕНО: hugging_face замість hautai
    result = await hugging_face.analyze_photo(image_bytes)

    if not result:
        raise HTTPException(
            status_code=503,
            detail="Модель ще завантажується або HF_TOKEN не налаштований. Спробуйте анкету"
        )

    _save(user["user_id"], result)
    return result

@router.get("/history")
def history(user=Depends(get_current_user)):
    rows = fetch_all(
        'SELECT a.*, p.name AS product_name FROM "Analysis" a'
        ' LEFT JOIN "Product" p ON p.product_id = a.product_id'
        ' WHERE a.user_id = %s ORDER BY a.date DESC LIMIT 20',
        (user["user_id"],)
    )
    return {"history": rows}

def _save(user_id: int, result: dict):
    source = result.get("source", "quiz")
    
    #Тепер розпізнається і хмарний ШІ, і локальний ШІ 
    if source in ["hugging_face", "local_ai_model", "ai_mock_fallback", "hugging_face_cv"]:
        analysis_type = "skin_photo"
    else:
        analysis_type = "manual_input"

    features = json.dumps({
        "concerns": result.get("concerns", []),
        "source": source,
        "confidence": result.get("confidence"),
    }, ensure_ascii=False)

    execute(
        'UPDATE "User" SET skin_type=%s, skin_features=%s WHERE user_id=%s',
        (result["skin_type"], features, user_id)
    )
    execute(
        'INSERT INTO "Analysis" (user_id, type_of_analysis, result_status, result_details)'
        ' VALUES (%s, %s::analysistype, %s, %s)',
        (user_id, analysis_type, result["skin_type"],
         json.dumps(result.get("concerns", []), ensure_ascii=False))
    )