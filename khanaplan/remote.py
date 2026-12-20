"""Optional: read the dish and price tables from Supabase instead of the CSV files.

This lets a price be changed in the database without publishing the site again.
If Supabase is off, slow or has broken rows, the CSV files are used, so the planner
always works.
"""
from __future__ import annotations

import io
import logging
import os
import time
import urllib.request

import pandas as pd

from .data import build_catalog, load_catalog
from .models import Catalog

KEEP_SECONDS = 600
TIMEOUT = 4
_cache: dict = {"at": 0.0, "catalog": None, "source": "csv"}


def _table(url: str, key: str, name: str) -> pd.DataFrame:
    request = urllib.request.Request(f"{url}/rest/v1/{name}?select=*", headers={"apikey": key, "Accept": "text/csv"})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return pd.read_csv(io.BytesIO(response.read()))


def current_catalog() -> tuple[Catalog, str]:
    """The catalog and where it came from: "supabase" or "csv"."""
    if _cache["catalog"] is not None and time.time() - _cache["at"] < KEEP_SECONDS:
        return _cache["catalog"], _cache["source"]

    url, key = os.getenv("SUPABASE_URL", "").rstrip("/"), os.getenv("SUPABASE_KEY", "")
    catalog, source = None, "csv"
    if url.startswith("https://") and key:
        try:
            ingredients = _table(url, key, "ingredients")
            ingredients["price_per_kg"] = (ingredients["market_price"] / ingredients["pack_kg"]
                                           * ingredients["adjust"])
            nutrition = ingredients[["id", "kcal", "protein", "edible_share"]]
            prices = ingredients.drop(columns=["kcal", "protein", "edible_share"])
            catalog = build_catalog(prices, nutrition, _table(url, key, "dishes"),
                                    _table(url, key, "dish_ingredients"))
            source = "supabase"
        except Exception as error:  # any problem at all: fall back to the CSV files
            logging.warning("Supabase data not used: %s", error)
    _cache.update(at=time.time(), catalog=catalog or load_catalog(), source=source)
    return _cache["catalog"], source
