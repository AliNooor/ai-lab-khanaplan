"""The AI part: the week as an Integer Linear Program (ILP).

Step 1, day menus (plain Python)
    A day menu is 1 breakfast + 2 different main dishes + a number of rotis.
    Calories and protein are rules about ONE day, so they can be tested here, before
    the solver starts. For each set of dishes we keep the fewest rotis that pass,
    because more rotis only cost more. Menus that cannot pass are thrown away.

Step 2, the ILP (PuLP)
    Decision variables
        z[m]  how many days use day menu m (0, 1 or 2)
        y[i]  1 if dish i is used at least once
        v[i]  1 if main dish i is used twice (only for leftovers)
    Objective
        minimise the grocery cost of the week
    Rules
        1. exactly 7 days are filled
        2. a dish is used at most 2 times
        3. at least 12 different dishes
        4. the week's cost is inside the budget
        5. enough main dishes cooked twice for the leftovers the user wants

Step 3, calendar (plain Python)
    The 7 chosen menus are put in the order that keeps repeated dishes apart, or
    turns a dinner into the next day's lunch when leftovers are wanted.

Why not one yes/no variable for every (day, slot, dish)? That was the first version.
Swapping Monday with Tuesday gives the same plan, so the solver checked the same week
thousands of times and did not finish in 8 seconds. With day menus the order of the
days is not part of the search, and a week takes well under a second.

The solver is HiGHS, called through PuLP. The proposal named CBC, but CBC ignored its
time limit on very tight weeks and ran for minutes, and it is too big for the website.
crosscheck.py still uses CBC to confirm the costs.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from itertools import combinations, permutations
from math import ceil

import pulp

from .models import DAYS, SLOTS, Catalog, Dish, Meal, Plan, Profile, Rules, Targets

TIME_LIMIT = 8  # seconds, so a plan is always ready in under 10
DIET_ALLOWS = {"any": {"veg", "egg", "meat"}, "egg": {"veg", "egg"}, "veg": {"veg"}}
EPS = 1e-9


class SolverTimeout(RuntimeError):
    """Time ran out before the solver found a week or proved that none exists."""


@dataclass(frozen=True)
class DayMenu:
    breakfast: str
    mains: tuple[str, str]
    roti: int
    cost: float

    @property
    def dishes(self) -> tuple[str, ...]:
        return (self.breakfast, *self.mains)


def allowed_dishes(catalog: Catalog, profile: Profile) -> list[Dish]:
    """Dishes left after the diet and the foods to avoid are removed."""
    avoid = set(profile.avoid)
    return [
        dish for dish in catalog.dishes.values()
        if dish.diet in DIET_ALLOWS[profile.diet]
        and dish.id not in profile.skip_dishes
        and not avoid & set(dish.recipe)
        and not (dish.takes_roti and "atta" in avoid)
    ]


def fewest_rotis(dishes: list[Dish], catalog: Catalog, targets: Targets, rules: Rules) -> int | None:
    """Fewest rotis that make this day pass the calorie and protein rules, or None."""
    with_roti = sum(dish.takes_roti for dish in dishes)
    kcal = sum(dish.kcal for dish in dishes) * targets.serving
    protein = sum(dish.protein for dish in dishes) * targets.serving
    roti = with_roti  # at least one roti with every roti dish
    if rules.use_calories:
        roti = max(roti, ceil((targets.kcal_low - kcal) / catalog.roti.kcal - EPS))
    if rules.use_protein:
        roti = max(roti, ceil((targets.protein - protein) / catalog.roti.protein - EPS))
    if roti > with_roti * rules.max_roti:
        return None
    if rules.use_calories and kcal + roti * catalog.roti.kcal > targets.kcal_high + EPS:
        return None
    return roti


def make_day_menus(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules) -> list[DayMenu]:
    """Step 1: every day menu that passes the daily rules."""
    dishes = allowed_dishes(catalog, profile)
    breakfasts = [i for i in dishes if "breakfast" in i.slots]
    mains = [i for i in dishes if "lunch" in i.slots]
    menus = []
    for breakfast in breakfasts:
        for pair in combinations(mains, 2):
            day = [breakfast, *pair]
            roti = fewest_rotis(day, catalog, targets, rules)
            if roti is not None:
                cost = sum(i.cost for i in day) * targets.serving + roti * catalog.roti.cost
                menus.append(DayMenu(breakfast.id, (pair[0].id, pair[1].id), roti, cost))
    return menus


def build_problem(menus: list[DayMenu], profile: Profile, rules: Rules, pairs: int = 0):
    """Step 2: write the week as an ILP. Returns the PuLP problem and its z variables."""
    problem = pulp.LpProblem("khanaplan", pulp.LpMinimize)
    z = [problem.add_variable(f"z_{n}", 0, rules.max_repeats, "Integer") for n in range(len(menus))]

    week_cost = pulp.lpSum(menu.cost * z[n] for n, menu in enumerate(menus))
    problem += week_cost                                                    # objective
    problem += pulp.lpSum(z) == len(DAYS)                                   # rule 1

    menus_with: dict[str, list[int]] = {}
    for n, menu in enumerate(menus):
        for dish_id in menu.dishes:
            menus_with.setdefault(dish_id, []).append(n)

    used, twice = [], []
    for dish_id, numbers in menus_with.items():
        times = pulp.lpSum(z[n] for n in numbers)
        problem += times <= rules.max_repeats                               # rule 2
        y = problem.add_variable(f"y_{dish_id}", cat="Binary")
        problem += y - times <= 0                                           # y can be 1 only if used
        used.append(y)
        if pairs and dish_id != menus[numbers[0]].breakfast:
            v = problem.add_variable(f"v_{dish_id}", cat="Binary")
            problem += 2 * v - times <= 0                                   # v can be 1 only if used twice
            twice.append(v)
    problem += pulp.lpSum(used) >= rules.min_distinct                       # rule 3
    if rules.use_budget:
        problem += week_cost <= profile.budget_per_person                   # rule 4
    if pairs:
        problem += pulp.lpSum(twice) >= pairs                               # rule 5
    return problem, z


def choose_menus(menus: list[DayMenu], profile: Profile, rules: Rules, pairs: int = 0) -> list[DayMenu] | None:
    """Solve the ILP. Returns the 7 day menus of the cheapest week, or None when the
    solver proves that no week follows every rule."""
    problem, z = build_problem(menus, profile, rules, pairs)
    stats = problem.solve(pulp.HiGHS(msg=False, timeLimit=TIME_LIMIT, gapRel=0))
    if not stats.has_solution:
        if "infeasible" not in stats.status.name.lower():
            raise SolverTimeout("The planner ran out of time. Please try again.")
        return None
    return [menu for n, menu in enumerate(menus) for _ in range(round(z[n].value()))]


def order_days(menus: list[DayMenu], leftovers: int) -> tuple[list[tuple[str, str, str]], int]:
    """Step 3: put the 7 menus on the calendar.

    Tries all 5,040 orders and, inside each, which main is lunch and which is dinner.
    Returns the days as (breakfast, lunch, dinner) and the number of leftover lunches.
    """
    sides = [[(m.breakfast, *m.mains), (m.breakfast, *reversed(m.mains))] for m in menus]

    def step(a, b) -> int:
        """Points for day b coming right after day a."""
        if leftovers and a[2] == b[1]:
            return 100                                   # dinner becomes the next lunch
        return -10 * len(set(a) & set(b))                # the same dish on 2 days in a row

    link = [[[[step(a, b) for b in sides[q]] for a in sides[p]] for q in range(len(menus))] for p in range(len(menus))]
    best_score, best = None, None
    for order in permutations(range(len(menus))):
        scores, trail = (0, 0), []
        for p, q in zip(order, order[1:]):
            table = link[p][q]
            options = [max((scores[s] + table[s][t], s) for s in (0, 1)) for t in (0, 1)]
            scores = (options[0][0], options[1][0])
            trail.append((options[0][1], options[1][1]))
        score = max(scores)
        if best_score is None or score > best_score:
            best_score, best = score, (order, scores.index(score), trail)

    order, side, trail = best
    chosen = [side]
    for previous in reversed(trail):
        side = previous[side]
        chosen.append(side)
    days = [sides[n][s] for n, s in zip(order, reversed(chosen))]
    return days, sum(a[2] == b[1] for a, b in zip(days, days[1:]))


def serve(day: tuple[str, str, str], roti: int, catalog: Catalog) -> dict[str, Meal]:
    """Share the day's rotis between the meals that need them, dinner and lunch first."""
    counts = {slot: int(catalog.dishes[dish_id].takes_roti) for slot, dish_id in zip(SLOTS, day)}
    while sum(counts.values()) < roti:
        slot = min((s for s in reversed(SLOTS) if counts[s]), key=lambda s: counts[s])
        counts[slot] += 1
    return {slot: Meal(dish_id, counts[slot]) for slot, dish_id in zip(SLOTS, day)}


def solve_week(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules = Rules()) -> Plan | None:
    """Cheapest week that follows every rule, or None when no such week exists."""
    start = time.perf_counter()
    menus = make_day_menus(catalog, profile, targets, rules)
    if not menus:
        return None

    # Two days can share both mains, and then only one of them can be a leftover.
    # In that rare case the ILP is asked for one more pair of dishes.
    for extra in range(4):
        pairs = profile.leftovers + extra if profile.leftovers else 0
        chosen = choose_menus(menus, profile, rules, pairs)
        if chosen is None:
            return None
        days, reused = order_days(chosen, profile.leftovers)
        if reused >= profile.leftovers:
            break
    else:
        return None

    rotis = {frozenset(m.dishes): m.roti for m in chosen}
    week = [serve(day, rotis[frozenset(day)], catalog) for day in days]
    return Plan(week, plan_cost(week, catalog, targets), "HiGHS", time.perf_counter() - start)


def plan_cost(week, catalog: Catalog, targets: Targets) -> float:
    """Cost of a week for one person."""
    return sum(catalog.dishes[m.dish_id].cost * targets.serving + catalog.roti.cost * m.roti
               for day in week for m in day.values())
