"""Independent checker. It re-adds every total from the raw recipes.

It does not trust the solver and does not reuse the solver's dish totals, so a mistake
in the ILP cannot hide here.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .data import ROTI_ATTA_GRAMS
from .models import DAYS, SLOTS, Catalog, Plan, Profile, Rules, Targets

TOLERANCE = 0.01  # rounding only
DIET_FORBIDS = {"any": set(), "egg": {"meat"}, "veg": {"meat", "egg"}}


@dataclass
class Report:
    checks: dict[str, bool]
    problems: list[str]
    day_kcal: list[float]
    day_protein: list[float]
    day_cost: list[float]
    cost: float
    distinct: int

    @property
    def passed(self) -> bool:
        return all(self.checks.values())


def check_plan(plan: Plan, catalog: Catalog, profile: Profile, targets: Targets, rules: Rules = Rules()) -> Report:
    """Test every rule again and list what is broken."""
    problems: dict[str, list[str]] = {
        rule: [] for rule in ("meals", "calories", "protein", "budget", "variety", "food choices", "leftovers")}
    uses: Counter = Counter()
    day_kcal, day_protein, day_cost = [], [], []

    if len(plan.week) != len(DAYS):
        problems["meals"].append(f"The week has {len(plan.week)} days.")

    for label, meals in zip(DAYS, plan.week):
        kcal = protein = cost = 0.0
        if set(meals) != set(SLOTS):
            problems["meals"].append(f"{label} does not have 3 meals.")
        for slot, meal in meals.items():
            dish = catalog.dishes[meal.dish_id]
            uses[dish.id] += 1
            if slot not in dish.slots:
                problems["meals"].append(f"{dish.name} is not a {slot} dish.")
            if not (1 <= meal.roti <= rules.max_roti if dish.takes_roti else meal.roti == 0):
                problems["meals"].append(f"{label} {slot} has {meal.roti} roti.")
            if dish.diet in DIET_FORBIDS[profile.diet]:
                problems["food choices"].append(f"{dish.name} does not fit the diet.")

            grams = [(i, g * targets.serving) for i, g in dish.recipe.items()]
            if meal.roti:
                grams.append(("atta", meal.roti * ROTI_ATTA_GRAMS))
            for ingredient_id, weight in grams:
                item = catalog.ingredients[ingredient_id]
                if ingredient_id in profile.avoid:
                    problems["food choices"].append(f"{dish.name} has {item.name}.")
                kcal += weight * item.edible_share * item.kcal / 100
                protein += weight * item.edible_share * item.protein / 100
                cost += weight * item.price_per_kg / 1000

        if not targets.kcal_low - TOLERANCE <= kcal <= targets.kcal_high + TOLERANCE:
            problems["calories"].append(f"{label} has {kcal:.0f} kcal.")
        if protein < targets.protein - TOLERANCE:
            problems["protein"].append(f"{label} has {protein:.0f} g protein.")
        if len({m.dish_id for m in meals.values()}) < len(meals):
            problems["variety"].append(f"{label} repeats a dish.")
        day_kcal.append(kcal)
        day_protein.append(protein)
        day_cost.append(cost)

    cost = sum(day_cost)
    if cost > profile.budget_per_person + TOLERANCE:
        problems["budget"].append(f"The week costs Rs {cost:.0f} per person.")
    for dish_id, count in uses.items():
        if count > rules.max_repeats:
            problems["variety"].append(f"{catalog.dishes[dish_id].name} is used {count} times.")
    if len(uses) < rules.min_distinct:
        problems["variety"].append(f"Only {len(uses)} different dishes.")
    reused = sum(today["lunch"].dish_id == before["dinner"].dish_id
                 for before, today in zip(plan.week, plan.week[1:])
                 if "lunch" in today and "dinner" in before)
    if reused < profile.leftovers:
        problems["leftovers"].append(f"Only {reused} leftover lunches.")

    return Report({rule: not found for rule, found in problems.items()},
                  [text for found in problems.values() for text in found],
                  day_kcal, day_protein, day_cost, cost, len(uses))
