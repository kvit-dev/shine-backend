import httpx

#Базові посилання Open Beauty Facts
BARCODE_URL = "https://world.openbeautyfacts.org/api/v2/product"
SEARCH_URL = "https://world.openbeautyfacts.org/cgi/search.pl"

async def get_by_barcode(barcode: str) -> dict | None:
    """Шукає продукт за штрих-кодом"""
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{BARCODE_URL}/{barcode}.json", timeout=10.0)
            
            if response.status_code == 200:
                data = response.json()
                
                #Статус 1 – продукт знайдено
                if data.get("status") == 1:
                    product = data.get("product", {})
                    return {
                        "name": product.get("product_name", "Невідомий засіб"),
                        "brand": product.get("brands", "Невідомий бренд"),
                        "ingredients_text": product.get("ingredients_text", ""),
                        "categories": product.get("categories", "")
                    }
        except Exception as e:
            print(f"[OpenBeauty] Помилка пошуку за штрих-кодом: {e}")
            
    return None

async def find_alternatives(category: str, avoid_ingredients: list[str]) -> list[dict]:
    """Шукає альтернативні засоби у тій самій категорії, без вказаних інгредієнтів"""
    
    #Базові параметри для розширеного пошуку
    params = {
        "action": "process",
        "json": "1",
        "tagtype_0": "categories",
        "tag_contains_0": "contains",
        "tag_0": category,
        "page_size": "20",
    }
    
    #Динамічно додаємо фільтри: "не містить [назва інгредієнта]"
    for i, ingredient in enumerate(avoid_ingredients, start=1):
        params[f"tagtype_{i}"] = "ingredients"
        params[f"tag_contains_{i}"] = "does_not_contain"
        params[f"tag_{i}"] = ingredient

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(SEARCH_URL, params=params, timeout=15.0)
            
            if response.status_code == 200:
                data = response.json()
                products = data.get("products", [])
                
                results = []
                for p in products:
                    #Беремо тільки ті продукти, у яких є назва
                    if p.get("product_name"):
                        results.append({
                            "name": p.get("product_name"),
                            "brand": p.get("brands", ""),
                        })
                        #максимум 5 найкращих альтернатив
                        if len(results) >= 5:
                            break
                return results
        except Exception as e:
            print(f"[OpenBeauty] Помилка пошуку альтернатив: {e}")
            
    return []