"""The ILP, the baseline and the checker."""
from dataclasses import replace
from itertools import combinations_with_replacement

import pytest

from khanaplan.checker import check_plan
from khanaplan.crosscheck import cbc_cost
from khanaplan.data import load_catalog
from khanaplan.greedy import greedy_week
from khanaplan.ilp import DayMenu, choose_menus, make_day_menus, order_days, solve_week
from khanaplan.models import Meal, Profile, Rules
from khanaplan.planner import make_plan, swap_meal
from khanaplan.shopping import shopping_list
from khanaplan.targets import make_targets

CATALOG = load_catalog()
ALI = Profile("male", 30, 78, 172, "light", "lose", 4, 3500)


@pytest.mark.parametrize("change", [{}, {"goal": "gain"}, {"diet": "veg", "goal": "maintain"},
                                    {"avoid": ("beef", "machli"), "goal": "maintain"}, {"leftovers": 1}, {"leftovers": 3}])
def test_every_plan_passes_the_checker(change):
    result = make_plan(replace(ALI, **change), CATALOG)
    assert result.plan and result.report.passed, result.no_plan


def test_ilp_is_never_dearer_than_a_valid_greedy_plan():
    profile = replace(ALI, goal="gain")
    targets = make_targets(profile)
    greedy = greedy_week(CATALOG, profile, targets)
    assert check_plan(greedy, CATALOG, profile, targets).passed
    assert solve_week(CATALOG, profile, targets).cost <= greedy.cost + 0.01


def test_ilp_matches_brute_force_on_a_small_problem():
    """Try every possible week of 8 menus by hand and compare with the solver."""
    menus = [DayMenu(f"b{n % 4}", (f"m{n}", f"m{(n * 3 + 1) % 8}x"), 1, 50 + n * 7 % 11) for n in range(8)]
    rules = Rules(min_distinct=14)
    best = None
    for week in combinations_with_replacement(menus, 7):
        dishes = [d for menu in week for d in menu.dishes]
        if max(dishes.count(d) for d in dishes) <= 2 and len(set(dishes)) >= 14:
            cost = sum(menu.cost for menu in week)
            best = cost if best is None else min(best, cost)
    chosen = choose_menus(menus, ALI, rules)
    assert best is not None and sum(menu.cost for menu in chosen) == pytest.approx(best)


def test_day_menus_use_the_fewest_rotis():
    targets = make_targets(ALI)
    roti = CATALOG.roti
    for menu in make_day_menus(CATALOG, ALI, targets, Rules()):
        dishes = [CATALOG.dishes[i] for i in menu.dishes]
        one_less = menu.roti - 1
        kcal = sum(d.kcal for d in dishes) * targets.serving + one_less * roti.kcal
        protein = sum(d.protein for d in dishes) * targets.serving + one_less * roti.protein
        assert one_less < sum(d.takes_roti for d in dishes) or kcal < targets.kcal_low or protein < targets.protein


def test_order_days_keeps_repeats_apart():
    menus = [DayMenu("b1", ("a", "c"), 0, 1), DayMenu("b1", ("a", "d"), 0, 1)] + \
            [DayMenu(f"b{n}", (f"p{n}", f"q{n}"), 0, 1) for n in range(2, 7)]
    days, reused = order_days(menus, 0)
    assert reused == 0 and all(not set(a) & set(b) for a, b in zip(days, days[1:]))


def test_checker_catches_a_bad_plan():
    result = make_plan(ALI, CATALOG)
    week = [dict(day) for day in result.plan.week]
    for day in week:
        day["dinner"] = Meal("daal_chawal", 0)
    report = check_plan(replace(result.plan, week=week), CATALOG, ALI, result.targets)
    assert not report.passed and not report.checks["variety"]
    poor = check_plan(result.plan, CATALOG, replace(ALI, budget_per_person=500), result.targets)
    assert [rule for rule, ok in poor.checks.items() if not ok] == ["budget"]


def test_shopping_list_adds_up_to_the_family_cost():
    result = make_plan(ALI, CATALOG)
    items = shopping_list(result.plan, CATALOG, ALI, result.targets)
    assert sum(i["cost"] for i in items) == pytest.approx(result.report.cost * 4, abs=0.5)


def test_swap_changes_only_that_day():
    easy = replace(ALI, goal="maintain")
    before = make_plan(easy, CATALOG)
    old = before.plan.week[2]["dinner"].dish_id
    after = swap_meal(easy, before.plan.week, 2, "dinner", catalog=CATALOG)
    assert after.report.passed and after.plan.week[2]["dinner"].dish_id != old
    changed = [(d, s) for d in range(7) for s in before.plan.week[d]
               if before.plan.week[d][s].dish_id != after.plan.week[d][s].dish_id]
    assert (2, "dinner") in changed and all(d == 2 for d, _ in changed)


def test_swap_changes_one_dish_when_one_dish_is_enough():
    easy = replace(ALI, goal="maintain")
    before = make_plan(easy, CATALOG)
    after = swap_meal(easy, before.plan.week, 0, "lunch", catalog=CATALOG)
    assert sum(a.dish_id != b.dish_id for x, y in zip(before.plan.week, after.plan.week)
               for a, b in zip(x.values(), y.values())) == 1


def test_second_solver_finds_the_same_cost():
    pytest.importorskip("cbcbox")
    easy = replace(ALI, goal="gain")
    targets = make_targets(easy)
    # More time than usual: CBC can need 20 seconds here on a slow computer.
    assert cbc_cost(CATALOG, easy, targets, seconds=60) == pytest.approx(solve_week(CATALOG, easy, targets).cost, abs=0.01)


def test_rejected_dish_stays_out_of_the_new_week():
    easy = replace(ALI, goal="maintain")
    dish = make_plan(easy, CATALOG).plan.week[0]["dinner"].dish_id
    result = make_plan(replace(easy, skip_dishes=(dish,)), CATALOG)
    assert dish not in {m.dish_id for day in result.plan.week for m in day.values()}


def test_swap_says_no_when_nothing_is_left():
    before = make_plan(ALI, CATALOG)
    after = swap_meal(ALI, before.plan.week, 0, "breakfast", rejected=list(CATALOG.dishes), catalog=CATALOG)
    assert after.plan is None and after.no_plan.rule == "swap"
