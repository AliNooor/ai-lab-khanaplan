"""Writes supabase/seed.sql from the CSV files: python scripts/make_seed.py

Run the file in the Supabase SQL editor after changing a CSV. It is safe to run twice.
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def quote(value) -> str:
    if pd.isna(value):
        return "''"
    return f"{value:g}" if isinstance(value, float) else str(value) if isinstance(value, int) \
        else "'" + str(value).replace("'", "''") + "'"


def insert(table: str, frame: pd.DataFrame, key: str) -> str:
    rows = ",\n".join("(" + ",".join(quote(v) for v in row) + ")" for row in frame.astype(object).to_numpy().tolist())
    updates = ", ".join(f"{c}=excluded.{c}" for c in frame.columns if c not in key.split(","))
    return f"insert into {table} ({','.join(frame.columns)}) values\n{rows}\non conflict ({key}) do update set {updates};\n"


def main() -> None:
    nutrition = pd.read_csv(DATA / "raw" / "usda_nutrition.csv")[["id", "kcal", "protein", "edible_share"]]
    ingredients = pd.read_csv(DATA / "raw" / "prices.csv").drop(columns=["source_detail"]).merge(nutrition, on="id")
    recipes = pd.read_csv(DATA / "dish_ingredients.csv")
    # One short line per dish keeps the file readable: 'dish','atta 80 anday 110'
    lines = ",\n".join(f"('{dish}','" + " ".join(f"{i} {g}" for i, g in zip(rows.ingredient_id, rows.grams)) + "')"
                       for dish, rows in recipes.groupby("dish_id", sort=False))
    sql = insert("ingredients", ingredients, "id") + insert("dishes", pd.read_csv(DATA / "dishes.csv"), "id") + (
        "delete from dish_ingredients;\n"
        "insert into dish_ingredients (dish_id, ingredient_id, grams)\n"
        "select d, m[1], m[2]::numeric from (values\n" + lines +
        "\n) as r(d, recipe), regexp_matches(recipe, '(\\w+) (\\d+)', 'g') as m;\n")
    (ROOT / "supabase" / "seed.sql").write_text(sql, encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
