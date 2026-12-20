"""KhanaPlan in the terminal.

    python main.py                 asks the questions one by one
    python main.py --demo          runs the sample from the proposal
    python main.py --goal lose --weight 78 --height 172 --age 30 --sex male --budget 3500 --family 4
"""
from __future__ import annotations

import argparse
import sys

from khanaplan.data import load_catalog
from khanaplan.ilp import SolverTimeout
from khanaplan.models import DAYS, SLOTS
from khanaplan.planner import Result, make_plan
from khanaplan.shopping import shopping_list
from khanaplan.targets import ProfileError, validate_profile

# profile field: (command line name, question, default)
QUESTIONS = {
    "goal": ("goal", "Goal (lose / maintain / gain)", "maintain"),
    "sex": ("sex", "Sex (male / female)", "male"),
    "age": ("age", "Age", "30"),
    "weight_kg": ("weight", "Weight in kg", "70"),
    "height_cm": ("height", "Height in cm", "170"),
    "activity": ("activity", "Activity (low / light / medium / high)", "light"),
    "family_size": ("family", "Family size", "4"),
    "budget_per_person": ("budget", "Budget in Rs per person a week", "3500"),
    "diet": ("diet", "Diet (any / egg / veg)", "any"),
    "avoid": ("avoid", "Foods to avoid, with commas (for example beef,machli)", ""),
    "leftovers": ("leftovers", "Lunches from last night's dinner (0 to 3)", "0"),
}
DEMO = {"goal": "lose", "sex": "male", "age": 30, "weight_kg": 78, "height_cm": 172, "activity": "light",
        "family_size": 4, "budget_per_person": 3500}


def read_answers() -> dict:
    """Answers from the command line. With no options at all, ask for each one."""
    parser = argparse.ArgumentParser(description="Plan a week of Pakistani home meals inside a budget.")
    parser.add_argument("--demo", action="store_true", help="run the sample profile")
    for flag, question, default in QUESTIONS.values():
        parser.add_argument(f"--{flag}", help=f"{question} [{default}]")
    args = vars(parser.parse_args())
    if args.pop("demo"):
        return dict(DEMO)
    if any(value is not None for value in args.values()):
        return {field: args[flag] if args[flag] is not None else default
                for field, (flag, _, default) in QUESTIONS.items()}
    print("Press Enter to accept the value in brackets.\n")
    return {field: input(f"{question} [{default}]: ").strip() or default
            for field, (_, question, default) in QUESTIONS.items()}


def show(result: Result, catalog) -> None:
    targets, profile = result.targets, result.profile
    print(f"\nTarget: {targets.kcal:,} kcal, {targets.protein} g protein a day")
    if result.no_plan:
        print(f"No plan. {result.no_plan.message}")
        return
    plan, report = result.plan, result.report
    for d, meals in enumerate(plan.week):
        names = []
        for slot in SLOTS:
            meal = meals[slot]
            names.append(catalog.dishes[meal.dish_id].name + (f" + {meal.roti} roti" if meal.roti else ""))
        print(f"{DAYS[d]}  {' | '.join(names)}   ({report.day_kcal[d]:.0f} kcal, {report.day_protein[d]:.0f} g)")
    family = profile.family_size
    print(f"\nCost Rs {report.cost * family:,.0f} of Rs {profile.budget_per_person * family:,.0f}"
          f"   All rules passed   {report.distinct} dishes   {plan.solver}, {plan.seconds:.1f} s")
    print("\nShopping list")
    for item in shopping_list(plan, catalog, profile, targets):
        print(f"  {item['name']:28}{item['amount']:>12}   Rs {item['cost']:>7,.0f}")


def main() -> int:
    catalog = load_catalog()
    try:
        show(make_plan(validate_profile(read_answers(), catalog.ingredients), catalog), catalog)
    except (ProfileError, SolverTimeout) as problem:
        print(f"\nSorry: {problem}")
        return 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
