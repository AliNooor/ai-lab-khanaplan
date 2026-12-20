"""Targets, bad input, "why no plan?", weekly check, data and the API."""
from dataclasses import replace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.index import app
from khanaplan import remote
from khanaplan.data import DATA_DIR, DataError, build_catalog, load_catalog, load_prices
from khanaplan.models import Profile
from khanaplan.planner import make_plan
from khanaplan.targets import ProfileError, make_targets, validate_profile
from khanaplan.weekly_check import weekly_check

CATALOG = load_catalog()
GOOD = {"sex": "male", "age": 30, "weight_kg": 78, "height_cm": 172, "activity": "light", "goal": "lose",
        "family_size": 4, "budget_per_person": 3500}
ALI = validate_profile(GOOD)
client = TestClient(app, raise_server_exceptions=False)


def test_mifflin_st_jeor_by_hand():
    # 10*78 + 6.25*172 - 5*30 + 5 = 1710, x 1.375 = 2351.25, - 500 = 1851 -> 1850
    targets = make_targets(ALI)
    assert (targets.kcal, targets.protein) == (1850, 94)


def test_calories_never_go_below_the_floor():
    assert make_targets(Profile("female", 78, 45, 150, "low", "maintain", 1, 3000), -450).kcal == 1200


@pytest.mark.parametrize("field, value", [
    ("age", "abc"), ("age", 12), ("age", 30.5), ("weight_kg", -5), ("weight_kg", "nan"), ("weight_kg", None),
    ("height_cm", 9999), ("budget_per_person", 0), ("budget_per_person", "inf"), ("family_size", 0),
    ("goal", "fly"), ("activity", []), ("diet", {}), ("avoid", ["pizza"]), ("avoid", 7), ("skip_dishes", ["burger"]), ("leftovers", 9),
    ("protein_goal", 25), ("weight_kg", 45)])
def test_bad_input_gets_a_message_not_a_crash(field, value):
    body = {"profile": {**GOOD, field: value}}
    with pytest.raises(ProfileError):
        validate_profile(body["profile"], CATALOG.ingredients, CATALOG.dishes)
    answer = client.post("/api/plan", json=body) if value not in ("nan", "inf") else None
    assert answer is None or (answer.status_code == 422 and answer.json()["error"])


def test_why_no_plan_names_the_budget_and_a_number_that_works():
    poor = make_plan(replace(ALI, budget_per_person=1500), CATALOG)
    assert poor.no_plan.rule == "budget"
    lowest = poor.no_plan.lowest_budget
    assert make_plan(replace(ALI, budget_per_person=lowest), CATALOG).plan
    assert not make_plan(replace(ALI, budget_per_person=lowest - 10), CATALOG).plan


def test_why_no_plan_names_protein_and_a_target_that_works():
    woman = Profile("female", 60, 75, 165, "low", "lose", 2, 9000)
    stuck = make_plan(woman, CATALOG)
    assert stuck.no_plan.rule == "protein" and stuck.no_plan.highest_protein
    assert make_plan(replace(woman, protein_goal=stuck.no_plan.highest_protein), CATALOG).plan


def test_why_no_plan_names_the_avoid_list():
    assert make_plan(replace(ALI, avoid=("pyaz",)), CATALOG).no_plan.rule == "food choices"


@pytest.mark.parametrize("goal, new, out, rule, kcal", [
    ("lose", 79.5, 0, "on track", 0), ("lose", 80, 6, "ate out a lot", 0), ("lose", 80, 1, "no progress", -150),
    ("lose", 78, 0, "losing too fast", 150), ("gain", 80, 0, "no progress", 150), ("gain", 80.4, 0, "on track", 0),
    ("maintain", 81, 0, "drifting up", -150), ("maintain", 80.2, 0, "on track", 0)])
def test_weekly_check(goal, new, out, rule, kcal):
    answer = weekly_check(goal, 80, new, out)
    assert (answer["rule"], answer["adjust_kcal"]) == (rule, kcal)


def test_data_is_complete_and_sensible():
    assert len(CATALOG.dishes) == 30
    for dish in CATALOG.dishes.values():
        assert 200 < dish.kcal < 900 and 5 < dish.protein < 45 and 30 < dish.cost < 300, dish.name


def test_missing_price_is_reported():
    prices = load_prices()
    prices.loc[prices["id"] == "atta", "price_per_kg"] = None
    with pytest.raises(DataError, match="atta"):
        build_catalog(prices, pd.read_csv(DATA_DIR / "raw" / "usda_nutrition.csv"),
                      pd.read_csv(DATA_DIR / "dishes.csv"), pd.read_csv(DATA_DIR / "dish_ingredients.csv"))


def test_api_plan_and_swap():
    easy = {**GOOD, "goal": "maintain"}
    plan = client.post("/api/plan", json={"profile": easy}).json()
    assert plan["ok"] and len(plan["week"]) == 7 and all(plan["checks"].values())
    assert plan["cost_family"] <= plan["budget_family"]
    week = [day["meals"] for day in plan["week"]]
    swapped = client.post("/api/swap", json={"profile": easy, "week": week, "day": 1, "slot": "lunch"}).json()
    assert swapped["ok"] and swapped["week"][1]["meals"]["lunch"]["dish_id"] != week[1]["lunch"]["dish_id"]


@pytest.mark.parametrize("path, body", [
    ("/api/plan", "not json"), ("/api/plan", "[]"), ("/api/plan", "{}"), ("/api/plan", '{"profile": 5}'),
    ("/api/swap", '{"profile": {}}'), ("/api/checkin", "{}"), ("/api/plan", "x" * 60_000)])
def test_api_refuses_rubbish_politely(path, body):
    answer = client.post(path, content=body)
    assert answer.status_code == 422 and answer.json()["error"]


def test_api_refuses_a_broken_week():
    for week in (None, [], [{}] * 7, [{"breakfast": {"dish_id": "x", "roti": 0}}] * 7):
        answer = client.post("/api/swap", json={"profile": GOOD, "week": week, "day": 0, "slot": "lunch"})
        assert answer.status_code == 422


def test_supabase_failure_falls_back_to_csv(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://127.0.0.1:9")
    monkeypatch.setenv("SUPABASE_KEY", "x")
    monkeypatch.setattr(remote, "_cache", {"at": 0.0, "catalog": None, "source": "csv"})
    catalog, source = remote.current_catalog()
    assert source == "csv" and len(catalog.dishes) == 30
