"""Approximate per-100g values for common Indian foods (cooked/as served).
Sourced from IFCT 2017 / USDA ranges and rounded. Replace with a verified
database (IFCT, USDA FoodData Central API) for production accuracy."""
PER_100G = {  # kcal, protein, carbs, fat, fiber
    "rice": (130, 2.7, 28, 0.3, 0.4), "idli": (130, 4, 26, 0.4, 1.0),
    "dosa": (168, 3.9, 29, 3.7, 1.0), "chapati": (297, 9.9, 46, 7.5, 4.9),
    "dal": (116, 7, 20, 0.4, 5), "chicken curry": (150, 14, 4, 8.5, 1),
    "chicken biryani": (170, 8.5, 21, 5.5, 1), "vegetables": (65, 2.5, 10, 2, 3),
    "banana": (89, 1.1, 23, 0.3, 2.6), "apple": (52, 0.3, 14, 0.2, 2.4),
    "egg": (155, 13, 1.1, 11, 0), "upma": (150, 3.5, 22, 5.5, 1.5),
    "pongal": (140, 4, 22, 4, 1),
}
KEYS = ("calories", "protein", "carbs", "fat", "fiber")

def lookup(name):
    n = name.lower().strip()
    if n in PER_100G: return PER_100G[n]
    for k, v in PER_100G.items():
        if k in n or n in k: return v
    return None

def compute(per100, grams):
    """Nutritional Value = (weight x value per 100g) / 100"""
    return {k: round(grams * v / 100, 1) for k, v in zip(KEYS, per100)}
