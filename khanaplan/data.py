"""Loads the CSV files with pandas and works out cost and nutrition of each dish."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from .models import SLOTS, Catalog, Dish, Ingredient, Roti

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
ROTI_ATTA_GRAMS = 50  # one medium home roti


class DataError(ValueError):
    """The dish or price data is broken."""


def load_prices(folder: Path = DATA_DIR) -> pd.DataFrame:
    """Price table with one extra column: rupees per kg at the local shop."""
    prices = pd.read_csv(folder / "raw" / "prices.csv")
    prices["price_per_kg"] = prices["market_price"] / prices["pack_kg"] * prices["adjust"]
    return prices


def build_catalog(prices: pd.DataFrame, nutrition: pd.DataFrame,
                  dishes: pd.DataFrame, recipes: pd.DataFrame) -> Catalog:
    """Join the four tables. Raises DataError instead of planning with bad numbers."""
    table = prices.merge(nutrition, on="id", how="left", validate="one_to_one")
    missing = table[["price_per_kg", "kcal", "protein", "edible_share"]].isna().any(axis=1)
    if missing.any():
        raise DataError(f"Missing price or nutrition for: {', '.join(table[missing]['id'])}")
    if (table["price_per_kg"] <= 0).any():
        raise DataError("Every price must be above zero.")

    ingredients = {
        row.id: Ingredient(row.id, row.name, float(row.price_per_kg), float(row.kcal),
                           float(row.protein), float(row.edible_share))
        for row in table.itertuples(index=False)
    }

    unknown = set(recipes["ingredient_id"]) - set(ingredients)
    if unknown:
        raise DataError(f"Recipes use unknown ingredients: {', '.join(sorted(unknown))}")

    built = {}
    for row in dishes.fillna("").itertuples(index=False):
        lines = recipes[recipes["dish_id"] == row.id]
        if lines.empty:
            raise DataError(f"Dish '{row.id}' has no recipe.")
        slots = tuple(row.slots.split("|"))
        if not set(slots) <= set(SLOTS):
            raise DataError(f"Dish '{row.id}' has an unknown meal slot.")
        recipe = {i: float(g) for i, g in zip(lines["ingredient_id"], lines["grams"])}
        cost, kcal, protein = recipe_totals(recipe, ingredients)
        built[row.id] = Dish(row.id, row.name, row.side, slots, row.serve_with, row.diet,
                             recipe, cost, kcal, protein)

    return Catalog(ingredients, built, Roti(*recipe_totals({"atta": ROTI_ATTA_GRAMS}, ingredients)))


def recipe_totals(recipe: dict[str, float], ingredients: dict[str, Ingredient]) -> tuple[float, float, float]:
    """Cost, calories and protein. Cost uses the bought weight, nutrition only the eaten part."""
    cost = kcal = protein = 0.0
    for ingredient_id, grams in recipe.items():
        item = ingredients[ingredient_id]
        eaten = grams * item.edible_share
        cost += grams / 1000 * item.price_per_kg
        kcal += eaten / 100 * item.kcal
        protein += eaten / 100 * item.protein
    return cost, kcal, protein


@lru_cache(maxsize=1)
def load_catalog() -> Catalog:
    """Catalog from the CSV files in data/."""
    return build_catalog(
        load_prices(),
        pd.read_csv(DATA_DIR / "raw" / "usda_nutrition.csv"),
        pd.read_csv(DATA_DIR / "dishes.csv"),
        pd.read_csv(DATA_DIR / "dish_ingredients.csv"),
    )
