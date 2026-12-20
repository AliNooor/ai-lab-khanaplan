"""Turns planner results into plain dictionaries for the website, and reads them back."""
from __future__ import annotations

from .models import DAYS, SLOTS, Catalog, Meal
from .planner import Result, make_plan, swap_meal
from .shopping import shopping_list
from .targets import ProfileError, read_whole, validate_profile

MAX_ADJUST = 450  # kcal: the weekly check can never drift further than this


def meta(catalog: Catalog) -> dict:
    """Dishes and ingredients, for the dish list and the "foods to avoid" picker."""
    return {
        "dishes": [{"id": d.id, "name": d.name, "side": d.side, "slots": d.slots, "serve_with": d.serve_with,
                    "diet": d.diet, "cost": round(d.cost), "kcal": round(d.kcal), "protein": round(d.protein),
                    "ingredients": [{"name": catalog.ingredients[i].name, "grams": g} for i, g in d.recipe.items()]}
                   for d in catalog.dishes.values()],
        "ingredients": [{"id": i.id, "name": i.name, "price_per_kg": round(i.price_per_kg)}
                        for i in catalog.ingredients.values()],
        "roti": {"cost": round(catalog.roti.cost, 1), "kcal": round(catalog.roti.kcal),
                 "protein": round(catalog.roti.protein, 1)},
    }


def plan_request(body: dict, catalog: Catalog) -> dict:
    profile = validate_profile(_section(body, "profile"), catalog.ingredients, catalog.dishes)
    return to_dict(make_plan(profile, catalog, _adjust(body)), catalog)


def swap_request(body: dict, catalog: Catalog) -> dict:
    profile = validate_profile(_section(body, "profile"), catalog.ingredients, catalog.dishes)
    rejected = body.get("rejected") or []
    if not isinstance(rejected, list) or not all(isinstance(r, str) for r in rejected):
        raise ProfileError("The list of rejected dishes is not valid.")
    day = read_whole(body.get("day"), "Day", 0, len(DAYS) - 1)
    return to_dict(swap_meal(profile, read_week(body.get("week"), catalog), day, str(body.get("slot")),
                             rejected, catalog, _adjust(body)), catalog)


def _section(body, key: str) -> dict:
    section = body.get(key) if isinstance(body, dict) else None
    if not isinstance(section, dict):
        raise ProfileError("Please fill in your profile first.")
    return section


def _adjust(body: dict) -> int:
    return read_whole(body.get("adjust_kcal") or 0, "Calorie change", -MAX_ADJUST, MAX_ADJUST)


def read_week(raw, catalog: Catalog) -> list[dict[str, Meal]]:
    """Rebuild a week that the browser sends back. Anything odd is refused."""
    try:
        week = [{slot: Meal(day[slot]["dish_id"], int(day[slot]["roti"])) for slot in SLOTS} for day in raw]
        known = all(meal.dish_id in catalog.dishes for day in week for meal in day.values())
    except (TypeError, KeyError, ValueError, OverflowError):
        raise ProfileError("The saved plan is not valid. Please make a new plan.") from None
    if len(week) != len(DAYS) or not known:
        raise ProfileError("The saved plan is not valid. Please make a new plan.")
    return week


def to_dict(result: Result, catalog: Catalog) -> dict:
    targets, profile = result.targets, result.profile
    out = {"ok": result.plan is not None,
           "targets": {"kcal": targets.kcal, "protein": targets.protein, "serving": targets.serving}}
    if result.no_plan:
        out["why"] = {"rule": result.no_plan.rule, "message": result.no_plan.message,
                      "lowest_budget": result.no_plan.lowest_budget,
                      "highest_protein": result.no_plan.highest_protein}
        return out

    plan, report = result.plan, result.report
    days = []
    for d, meals in enumerate(plan.week):
        day = {"day": DAYS[d], "kcal": round(report.day_kcal[d]), "protein": round(report.day_protein[d]),
               "cost": round(report.day_cost[d]), "meals": {}}
        for slot, meal in meals.items():
            dish = catalog.dishes[meal.dish_id]
            leftover = slot == "lunch" and d > 0 and plan.week[d - 1]["dinner"].dish_id == meal.dish_id
            day["meals"][slot] = {
                "dish_id": dish.id, "name": dish.name, "side": dish.side, "roti": meal.roti, "leftover": leftover,
                "cost": round(dish.cost * targets.serving + catalog.roti.cost * meal.roti),
                "kcal": round(dish.kcal * targets.serving + catalog.roti.kcal * meal.roti),
                "protein": round(dish.protein * targets.serving + catalog.roti.protein * meal.roti),
            }
        days.append(day)

    out.update(
        week=days,
        cost_per_person=round(report.cost),
        cost_family=round(report.cost * profile.family_size),
        budget_family=round(profile.budget_per_person * profile.family_size),
        distinct=report.distinct,
        checks=report.checks,
        shopping=shopping_list(plan, catalog, profile, targets),
        solver={"name": plan.solver, "seconds": round(plan.seconds, 2)},
    )
    return out
