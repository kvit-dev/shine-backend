import re

def parse_inci(ingredients_raw: str) -> list[str]:
    """Розбиває сирий текст складу на список інгредієнтів"""
    if not ingredients_raw:
        return []
    #Прибираємо слово "Ingredients:" і розбиваємо по комі
    clean_text = re.sub(r'(?i)^(ingredients:|склад:)\s*', '', ingredients_raw)
    items = [item.strip().strip('.').capitalize() for item in clean_text.split(',')]
    return [i for i in items if i]

async def analyze(inci_list: list[str], skin_type: str) -> list[dict]:
    """Мок-аналіз інгредієнтів для демонстрації (PoC)"""
    results = []
    
    #Невелика база популярних інгредієнтів
    mock_db = {
        "Aqua": {"function": "Solvent", "severity": "good", "comedogenicity": 0, "irritancy": 0},
        "Glycerin": {"function": "Moisturizer", "severity": "good", "comedogenicity": 0, "irritancy": 0},
        "Niacinamide": {"function": "Brightening, Anti-acne", "severity": "good", "comedogenicity": 0, "irritancy": 0},
        "Fragrance": {"function": "Perfume", "severity": "caution", "comedogenicity": 0, "irritancy": 2, "is_allergen": True},
        "Parfum": {"function": "Perfume", "severity": "caution", "comedogenicity": 0, "irritancy": 2, "is_allergen": True},
        "Alcohol denat": {"function": "Solvent, Astringent", "severity": "avoid", "comedogenicity": 0, "irritancy": 3},
        "Dimethicone": {"function": "Emollient", "severity": "caution", "comedogenicity": 1, "irritancy": 0},
    }

    for ing in inci_list:
        #Шукаємо збіг у базі (ігноруючи регістр)
        match = next((v for k, v in mock_db.items() if k.lower() in ing.lower()), None)
        
        if match:
            data = {"name": ing, **match}
        else:
            #Значення для невідомих інгредієнтів
            data = {"name": ing, "function": "Conditioning", "severity": "good", "comedogenicity": 0, "irritancy": 0}
        results.append(data)
        
    return results

def score(ingredients: list[dict], skin_type: str) -> dict:
    """Підраховує фінальний бал безпеки засобу від 0 до 100"""
    if not ingredients:
        return {"score": 0, "status": "caution", "problematic": [], "positive": []}
        
    prob = [i for i in ingredients if i.get("severity") in ["caution", "avoid"]]
    pos = [i for i in ingredients if i.get("severity") == "good"]
    
    base_score = 100 - (len(prob) * 15)
    base_score = max(0, base_score) #бал не може бути менше 0
    
    status = "good"
    if base_score < 40: status = "avoid"
    elif base_score < 75: status = "caution"
    
    return {
        "score": base_score,
        "status": status,
        "problematic": prob,
        "positive": pos
    }