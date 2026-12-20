"""Measures the ILP against the greedy baseline on 100 made-up profiles.

    python evaluate.py

Writes docs/results.csv (one row per profile) and docs/results.json (the summary).
The profiles come from a fixed random seed, so every run tests the same people.
"""
from __future__ import annotations

import json
import os
import random
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path

import pandas as pd

from khanaplan.checker import check_plan
from khanaplan.crosscheck import cbc_cost
from khanaplan.data import load_catalog
from khanaplan.diagnose import explain_no_plan
from khanaplan.greedy import greedy_week
from khanaplan.ilp import solve_week
from khanaplan.models import Profile
from khanaplan.targets import ProfileError, make_targets, validate_profile

SEED = 44
DOCS = Path(__file__).parent / "docs"


def make_profiles(count: int = 100) -> list[Profile]:
    rng = random.Random(SEED)
    profiles = []
    while len(profiles) < count:
        sex = rng.choice(["male", "female"])
        raw = {
            "sex": sex, "age": rng.randint(18, 65),
            "height_cm": round(rng.gauss(171 if sex == "male" else 157, 6)),
            "weight_kg": round(rng.gauss(74 if sex == "male" else 63, 11)),
            "activity": rng.choice(["low", "light", "medium", "high"]),
            "goal": rng.choice(["lose", "maintain", "gain"]),
            "family_size": rng.randint(1, 8),
            "budget_per_person": rng.randrange(1000, 4001, 50),
            "diet": rng.choices(["any", "egg", "veg"], [8, 1, 1])[0],
            "avoid": rng.choice([[], [], [], ["beef"], ["machli"], ["baingan", "bhindi"]]),
        }
        try:
            profiles.append(validate_profile(raw))
        except ProfileError:
            continue  # for example "lose weight" for someone who is already thin
    return profiles


def test_profile(profile: Profile) -> dict:
    """Both planners on one person, judged by the same checker."""
    catalog, targets = load_catalog(), make_targets(profile)
    row = {"goal": profile.goal, "diet": profile.diet, "kcal": targets.kcal, "protein": targets.protein,
           "budget": profile.budget_per_person}

    plan = solve_week(catalog, profile, targets)
    row["ilp_found"] = plan is not None
    if plan:
        report = check_plan(plan, catalog, profile, targets)
        row.update(ilp_pass=report.passed, ilp_cost=report.cost, ilp_dishes=report.distinct, ilp_seconds=plan.seconds)
        row["cbc_cost"] = cbc_cost(catalog, profile, targets)
    else:
        why = explain_no_plan(catalog, profile, targets)
        row["why"] = why.rule
        if why.lowest_budget:  # the number we show must work, and Rs 10 less must not
            at = solve_week(catalog, replace(profile, budget_per_person=why.lowest_budget), targets)
            below = solve_week(catalog, replace(profile, budget_per_person=why.lowest_budget - 10), targets)
            row["lowest_budget_right"] = at is not None and below is None
        if why.highest_protein:  # same test for protein, with no budget limit
            rich = replace(profile, budget_per_person=1e5)
            at = solve_week(catalog, rich, replace(targets, protein=why.highest_protein))
            above = solve_week(catalog, rich, replace(targets, protein=why.highest_protein + 1))
            row["highest_protein_right"] = at is not None and above is None

    greedy = greedy_week(catalog, profile, targets)
    row["greedy_pass"] = False
    if greedy:
        report = check_plan(greedy, catalog, profile, targets)
        row.update(greedy_pass=report.passed, greedy_cost=report.cost, greedy_dishes=report.distinct,
                   greedy_broke=", ".join(rule for rule, ok in report.checks.items() if not ok))
    plain = greedy_week(catalog, profile, targets, repair=False)
    row["plain_pass"] = bool(plain) and check_plan(plain, catalog, profile, targets).passed
    return row


def broken_profiles() -> list[tuple[Profile, str]]:
    """People whose week is impossible for a reason we planted, so we know the right answer."""
    catalog = load_catalog()
    cases = []
    for profile in make_profiles(60):
        plan = solve_week(catalog, replace(profile, budget_per_person=1e5), make_targets(profile))
        if plan and len(cases) < 10:
            cases.append((replace(profile, budget_per_person=plan.cost * 0.8), "budget"))
    rich = Profile("male", 30, 70, 172, "light", "maintain", 4, 1e5)
    for avoid in (("atta",), ("pyaz",), ("oil",), ("atta", "chawal"), ("pyaz", "tamatar")):
        cases.append((replace(rich, avoid=avoid), "food choices"))
    for age, height in ((80, 175), (75, 172), (78, 180), (72, 170), (80, 168)):
        # Few calories but a lot of protein: 1.2 g per kg inside about 1,200 to 1,400 kcal.
        cases.append((Profile("female", age, 27 * (height / 100) ** 2, height, "low", "lose", 2, 1e5), "protein"))
    return cases


def name_rule(case: tuple[Profile, str]) -> bool:
    profile, planted = case
    catalog, targets = load_catalog(), make_targets(profile)
    if solve_week(catalog, profile, targets):
        return False
    return explain_no_plan(catalog, profile, targets).rule == planted


def main() -> None:
    cases = broken_profiles()
    with ProcessPoolExecutor(max_workers=max(1, min(3, (os.cpu_count() or 2) - 1))) as pool:
        table = pd.DataFrame(pool.map(test_profile, make_profiles(), chunksize=5))
        named = list(pool.map(name_rule, cases))

    found = table[table["ilp_found"]]
    both = found[found["greedy_pass"]]
    saving = (1 - both["ilp_cost"] / both["greedy_cost"]) * 100
    summary = {
        "profiles": len(table),
        "possible_weeks": len(found),
        "ilp_rules_passed_pct": round(found["ilp_pass"].mean() * 100, 1),
        "greedy_rules_passed_pct": round(found["greedy_pass"].mean() * 100, 1),
        "plain_greedy_rules_passed_pct": round(found["plain_pass"].mean() * 100, 1),
        "compared_on": len(both),
        "ilp_cheaper_pct_mean": round(saving.mean(), 1),
        "ilp_cheaper_pct_max": round(saving.max(), 1),
        "dishes_min": int(found["ilp_dishes"].min()),
        "dishes_mean": round(found["ilp_dishes"].mean(), 1),
        "seconds_mean": round(found["ilp_seconds"].mean(), 2),
        "seconds_max": round(found["ilp_seconds"].max(), 2),
        "cbc_answers": f"{found['cbc_cost'].notna().sum()}/{len(found)}",
        "cbc_same_cost": f"{((found['cbc_cost'] - found['ilp_cost']).abs() < 0.01).sum()}/{found['cbc_cost'].notna().sum()}",
        "no_plan": len(table) - len(found),
        "lowest_budget_right_pct": round(table["lowest_budget_right"].dropna().astype(bool).mean() * 100, 1),
        "protein_fix_offered": f"{table['highest_protein_right'].notna().sum()}/{(table['why'] == 'protein').sum()}",
        "protein_fix_right_pct": round(table["highest_protein_right"].dropna().astype(bool).mean() * 100, 1),
        "planted_rules_named": f"{sum(named)}/{len(named)}",
    }
    DOCS.mkdir(exist_ok=True)
    table.round(2).to_csv(DOCS / "results.csv", index=False)
    (DOCS / "results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    for name, value in summary.items():
        print(f"{name:32}{value}")
    print("\nWhy there was no plan:", table["why"].value_counts().to_dict())
    print("Rules the greedy planner broke:", found["greedy_broke"].value_counts().to_dict())
    print("Planted cases missed:", [(rule, i) for i, ((_, rule), ok) in enumerate(zip(cases, named)) if not ok])


if __name__ == "__main__":
    main()
