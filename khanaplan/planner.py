"""Puts the steps together: profile -> targets -> ILP -> checker -> result."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from .checker import Report, check_plan
from .data import load_catalog
from .diagnose import explain_no_plan
from .ilp import make_day_menus, plan_cost, serve, solve_week
from .models import DAYS, SLOTS, Catalog, Meal, NoPlan, Plan, Profile, Rules, Targets
from .targets import ProfileError, make_targets


@dataclass
class Result:
    """Either plan and report are set, or no_plan is."""
    profile: Profile
    targets: Targets
    plan: Plan | None = None
    report: Report | None = None
    no_plan: NoPlan | None = None


def make_plan(profile: Profile, catalog: Catalog | None = None, adjust_kcal: int = 0) -> Result:
    """Plan a week, or explain why there is none. Never returns an unchecked plan."""
    catalog = catalog or load_catalog()
    targets = make_targets(profile, adjust_kcal)
    plan = solve_week(catalog, profile, targets)
    if plan is None:
        return Result(profile, targets, no_plan=explain_no_plan(catalog, profile, targets))
    report = check_plan(plan, catalog, profile, targets)
    if not report.passed:
        raise RuntimeError("The checker rejected the solver's plan: " + "; ".join(report.problems))
    return Result(profile, targets, plan, report)


def swap_meal(profile: Profile, week: list[dict[str, Meal]], day: int, slot: str, rejected=(),
              catalog: Catalog | None = None, adjust_kcal: int = 0) -> Result:
    """Replace one meal and keep every rule. The other 6 days never change.

    First choice is to change only that meal. If no single dish fits (a tight protein
    target, for example), the rest of that day may change too. Among equal choices the
    cheapest wins. One day has about 1,000 menus, so trying them all needs no solver.
    """
    catalog = catalog or load_catalog()
    targets, rules = make_targets(profile, adjust_kcal), Rules()
    if len(week) != len(DAYS) or not 0 <= day < len(week) or slot not in SLOTS:
        raise ProfileError("That meal does not exist.")

    old = tuple(week[day][s].dish_id for s in SLOTS)
    skip = {*rejected, week[day][slot].dish_id}
    uses = Counter(m.dish_id for d, meals in enumerate(week) if d != day for m in meals.values())
    options = []
    for menu in make_day_menus(catalog, profile, targets, rules):
        if skip & set(menu.dishes) or any(uses[i] >= rules.max_repeats for i in menu.dishes):
            continue
        for mains in (menu.mains, menu.mains[::-1]):
            names = (menu.breakfast, *mains)
            changed = sum(a != b for a, b in zip(old, names))
            options.append((changed, menu.cost, names, menu.roti))

    for _, _, names, roti in sorted(options):
        new_week = [serve(names, roti, catalog) if d == day else meals for d, meals in enumerate(week)]
        plan = Plan(new_week, plan_cost(new_week, catalog, targets), "swap")
        report = check_plan(plan, catalog, profile, targets)
        if report.passed:
            return Result(profile, targets, plan, report)
    return Result(profile, targets, no_plan=NoPlan("swap", "No other dish fits here without breaking a rule."))
