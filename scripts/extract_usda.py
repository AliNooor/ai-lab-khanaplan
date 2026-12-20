"""Pull the few foods we need out of the USDA SR Legacy download.

Usage: python scripts/extract_usda.py path/to/FoodData_Central_sr_legacy_food_csv_2018-04.zip
Download (6 MB): https://fdc.nal.usda.gov/download-datasets
Writes data/raw/usda_nutrition.csv (values per 100 g of the edible part).
"""
import csv
import io
import sys
import zipfile
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
NUTRIENTS = {"1008": "kcal", "1003": "protein", "1004": "fat", "1005": "carbs"}

# our ingredient id -> (USDA food id, share of the bought weight that is eaten)
FOODS = {
    "atta": (168893, 1), "chawal": (169756, 1), "daal_masoor": (174284, 1),
    "daal_mash": (174259, 1), "daal_chana": (173756, 1), "anday": (171287, 0.88),
    "doodh": (172217, 1), "dahi": (171284, 1), "chicken": (171052, 0.68),
    "chicken_keema": (171116, 1), "beef": (168668, 0.75), "aloo": (170026, 0.9),
    "pyaz": (170000, 0.9), "tamatar": (170457, 0.95), "lehsan": (169230, 0.87),
    "oil": (171411, 1), "ghee": (171314, 1), "cheeni": (169655, 1),
    "chai_patti": (None, 1), "masala": (170932, 1), "palak": (168462, 0.75),
    "gobhi": (169986, 0.6), "bhindi": (169260, 0.88), "baingan": (169228, 0.85),
    "matar": (170419, 0.45), "gajar": (170393, 0.85), "adrak": (169231, 0.9),
    "hari_mirch": (170497, 0.9), "besan": (174288, 1), "chanay": (173756, 1),
    "daliya": (170688, 1), "maida": (169761, 1), "suji": (168933, 1),
    "laal_lobia": (173744, 1), "safaid_lobia": (173758, 1), "machli": (171952, 0.55),
}


def main(zip_path: str) -> None:
    wanted = {str(fdc) for fdc, _ in FOODS.values() if fdc}
    with zipfile.ZipFile(zip_path) as archive:
        def rows(filename):
            member = next(n for n in archive.namelist() if n.endswith("/" + filename))
            return csv.DictReader(io.TextIOWrapper(archive.open(member), "utf-8"))

        names = {r["fdc_id"]: r["description"] for r in rows("food.csv") if r["fdc_id"] in wanted}
        values = {}
        for r in rows("food_nutrient.csv"):
            if r["fdc_id"] in wanted and r["nutrient_id"] in NUTRIENTS:
                values.setdefault(r["fdc_id"], {})[NUTRIENTS[r["nutrient_id"]]] = float(r["amount"])

    with open(RAW / "usda_nutrition.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["id", "fdc_id", "usda_name", "edible_share", *NUTRIENTS.values()])
        for ingredient, (fdc, share) in FOODS.items():
            food = values.get(str(fdc), {})
            # Dry tea leaves are strained out, so chai patti counts as zero.
            name = names.get(str(fdc), "Not eaten (strained out)")
            out.writerow([ingredient, fdc or "", name, share, *(food.get(n, 0) for n in NUTRIENTS.values())])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
