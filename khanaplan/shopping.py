"""Turns a week into one shopping list for the whole family."""
from __future__ import annotations

import math
from collections import defaultdict

from .data import ROTI_ATTA_GRAMS
from .models import Catalog, Plan, Profile, Targets

EGG_GRAMS = 55
MILK_GRAMS_PER_LITRE = 1030


def shopping_list(plan: Plan, catalog: Catalog, profile: Profile, targets: Targets) -> list[dict]:
    """Every ingredient with the amount to buy and its cost, dearest first."""
    grams: dict[str, float] = defaultdict(float)
    for day in plan.week:
        for meal in day.values():
            for ingredient_id, weight in catalog.dishes[meal.dish_id].recipe.items():
                grams[ingredient_id] += weight * targets.serving
            if meal.roti:
                grams["atta"] += meal.roti * ROTI_ATTA_GRAMS

    items = []
    for ingredient_id, weight in grams.items():
        item = catalog.ingredients[ingredient_id]
        total = weight * profile.family_size
        items.append({"id": item.id, "name": item.name, "amount": show_amount(item.id, total),
                      "cost": round(total / 1000 * item.price_per_kg, 2)})
    return sorted(items, key=lambda i: -i["cost"])


def show_amount(ingredient_id: str, grams: float) -> str:
    """Amounts the way a shopkeeper hears them."""
    if ingredient_id == "anday":
        return f"{math.ceil(round(grams / EGG_GRAMS, 6))} eggs"
    if ingredient_id == "doodh":
        return f"{grams / MILK_GRAMS_PER_LITRE:.1f} litre"
    if grams >= 1000:
        return f"{grams / 1000:.2f} kg"
    return f"{max(5, math.ceil(grams / 5) * 5)} g"
