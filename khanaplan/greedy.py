"""The baseline to beat: a greedy planner that works like a careful person would.

It goes day by day and takes the cheapest dish that still fits. If the day is short
of protein or calories it makes the cheapest repair it can see. It never looks ahead
to later days and never goes back, which is exactly what the ILP does better.
"""
from __future__ import annotations

import time
from collections import Counter

from .ilp import allowed_dishes, plan_cost
from .models import DAYS, SLOTS, Catalog, Meal, Plan, Profile, Rules, Targets


def greedy_week(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules = Rules(),
                repair: bool = True) -> Plan | None:
    """A full week, or None when the dishes run out. The week may break some rules:
    the checker decides that, the same way it does for the ILP.
    With repair=False it is the simplest version: always the cheapest dish."""
    start = time.perf_counter()
    dishes = sorted(allowed_dishes(catalog, profile), key=lambda i: i.cost)
    uses: Counter = Counter()
    week = []

    for day in range(len(DAYS)):
        meals: dict[str, Meal] = {}
        for slot in SLOTS:
            today = {m.dish_id for m in meals.values()}
            options = [i for i in dishes if slot in i.slots and i.id not in today and uses[i.id] < rules.max_repeats]
            if not options:
                return None
            # Variety: once too few slots remain, only new dishes are allowed.
            slots_left = (len(DAYS) - day) * len(SLOTS) - len(meals)
            still_needed = rules.min_distinct - sum(1 for count in uses.values() if count)
            fresh = [i for i in options if not uses[i.id]]
            if still_needed >= slots_left and fresh:
                options = fresh
            meals[slot] = Meal(options[0].id, 1 if options[0].takes_roti else 0)
            uses[options[0].id] += 1
        if repair:
            _repair_day(meals, dishes, uses, catalog, targets, rules)
        week.append(meals)

    return Plan(week, plan_cost(week, catalog, targets), "greedy", time.perf_counter() - start)


def _totals(meals, catalog: Catalog, targets: Targets) -> tuple[float, float, float]:
    """Calories, protein and cost of one day."""
    kcal = protein = cost = 0.0
    for meal in meals.values():
        dish = catalog.dishes[meal.dish_id]
        kcal += dish.kcal * targets.serving + catalog.roti.kcal * meal.roti
        protein += dish.protein * targets.serving + catalog.roti.protein * meal.roti
        cost += dish.cost * targets.serving + catalog.roti.cost * meal.roti
    return kcal, protein, cost


def _shortfall(meals, catalog: Catalog, targets: Targets) -> float:
    """0 when the day is fine. Bigger means further from the targets."""
    kcal, protein, _ = _totals(meals, catalog, targets)
    kcal_off = max(0.0, targets.kcal_low - kcal, kcal - targets.kcal_high) / targets.kcal
    return kcal_off + max(0.0, targets.protein - protein) / targets.protein


def _repair_day(meals, dishes, uses: Counter, catalog: Catalog, targets: Targets, rules: Rules) -> None:
    """Keep making the one change that fixes the most per extra rupee."""
    for _ in range(30):
        short = _shortfall(meals, catalog, targets)
        if short <= 1e-9:
            return
        old_cost = _totals(meals, catalog, targets)[2]
        today = {m.dish_id for m in meals.values()}
        best = None
        for slot, meal in meals.items():
            choices = []
            if catalog.dishes[meal.dish_id].takes_roti:
                choices += [Meal(meal.dish_id, n) for n in (meal.roti - 1, meal.roti + 1) if 1 <= n <= rules.max_roti]
            choices += [Meal(i.id, max(1, meal.roti) if i.takes_roti else 0) for i in dishes
                        if slot in i.slots and i.id not in today and uses[i.id] < rules.max_repeats]
            for choice in choices:
                trial = {**meals, slot: choice}
                gain = short - _shortfall(trial, catalog, targets)
                if gain <= 1e-9:
                    continue
                extra = max(_totals(trial, catalog, targets)[2] - old_cost, 0.01)
                if best is None or gain / extra > best[0]:
                    best = (gain / extra, slot, choice)
        if best is None:
            return
        _, slot, choice = best
        uses[meals[slot].dish_id] -= 1
        uses[choice.dish_id] += 1
        meals[slot] = choice
