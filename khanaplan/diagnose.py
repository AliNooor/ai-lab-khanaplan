"""Answers "why no plan?".

Idea: switch off one rule at a time and solve again. If the week becomes possible,
that rule was the problem. The budget is tried first because it is the most common
one, and it has a useful fix: the cost of the cheapest week without a budget rule IS
the lowest budget that works.
"""
from __future__ import annotations

import math
from dataclasses import replace

from .ilp import solve_week
from .models import Catalog, NoPlan, Profile, Rules, Targets
from .targets import lowest_safe_protein


def explain_no_plan(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules = Rules()) -> NoPlan:
    """Name the rule that makes the week impossible, and the fix when there is one."""
    def solve_without(p: Profile = profile, **changes):
        return solve_week(catalog, p, targets, replace(rules, use_budget=False, **changes))

    cheapest = solve_without()
    if cheapest:
        lowest = math.ceil(cheapest.cost / 10) * 10  # round up, so the number we show really works
        return NoPlan("budget", f"Budget is the problem. Lowest that works: Rs {lowest:,} per person a week.", lowest)

    picky = profile.avoid or profile.skip_dishes or profile.diet != "any"
    if picky and solve_without(replace(profile, avoid=(), skip_dishes=(), diet="any")):
        return NoPlan("food choices", "Too many foods are ruled out to fill the week. "
                                      "Take a food off your avoid list or allow more dish types.")
    if solve_without(use_protein=False):
        message = (f"Protein is the problem. No week of these dishes reaches {targets.protein} g "
                   f"a day within {targets.kcal:,} kcal.")
        highest = highest_protein(catalog, profile, targets, rules)
        if highest:
            message += f" Highest that works: {highest} g."
        return NoPlan("protein", message, highest_protein=highest)
    if solve_without(use_calories=False):
        return NoPlan("calories", f"Calories are the problem. No week of these dishes lands near "
                                  f"{targets.kcal:,} kcal every day.")
    if solve_without(min_distinct=0, max_repeats=21):
        return NoPlan("variety", "Variety is the problem. There are too few dishes for a week without repeats.")
    return NoPlan("several rules", "Several rules clash at once. Try a different goal or fewer foods to avoid.")


def highest_protein(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules) -> int | None:
    """Binary search for the highest daily protein with a possible week.
    None when even the safe minimum (0.8 g per kg) is out of reach."""
    def works(grams: int) -> bool:
        return solve_week(catalog, profile, replace(targets, protein=grams), replace(rules, use_budget=False)) is not None

    low, high = lowest_safe_protein(profile), targets.protein  # high is known to fail
    if low >= high or not works(low):
        return None
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if works(middle) else (low, middle)
    return low
