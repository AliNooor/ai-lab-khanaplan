"""Small rule-based expert system for the weekly weight check."""
from __future__ import annotations

from .targets import GOAL_KCAL, ProfileError, read_choice, read_number, read_whole

STEP = 150         # kcal a day to add or remove
STILL = 0.2        # kg: a smaller change than this is just water
MANY_MEALS_OUT = 4


def weekly_check(goal, last_weight, new_weight, meals_out) -> dict:
    """Says what to do next week. Returns the rule that fired, so it can be explained."""
    goal = read_choice(goal, "Goal", GOAL_KCAL)
    last = read_number(last_weight, "Last weight (kg)", 35, 200)
    new = read_number(new_weight, "New weight (kg)", 35, 200)
    out = read_whole(meals_out, "Meals eaten out", 0, 21)
    change = round(new - last, 2)
    if abs(change) > 5:
        raise ProfileError("That is a change of more than 5 kg in a week. Please check the numbers.")

    def result(rule: str, kcal: int, message: str) -> dict:
        return {"rule": rule, "adjust_kcal": kcal, "change_kg": change, "message": message}

    if goal == "lose":
        if change < -1.0:
            return result("losing too fast", STEP, f"You are losing weight fast. Eat {STEP} kcal more a day.")
        if change <= -STILL:
            return result("on track", 0, "You are on track. Keep the same plan.")
        if out >= MANY_MEALS_OUT:
            return result("ate out a lot", 0, "Your weight did not drop, but you ate out a lot. "
                                              "Keep the same calories and eat at home more.")
        return result("no progress", -STEP, f"Your weight did not drop. Eat {STEP} kcal less a day.")

    if goal == "gain":
        if change > 0.7:
            return result("gaining too fast", -STEP, f"You are gaining fast. Eat {STEP} kcal less a day.")
        if change >= 0.1:
            return result("on track", 0, "You are on track. Keep the same plan.")
        return result("no progress", STEP, f"Your weight did not go up. Eat {STEP} kcal more a day.")

    if abs(change) <= 0.5:
        return result("on track", 0, "Your weight is steady. Keep the same plan.")
    if change > 0 and out >= MANY_MEALS_OUT:
        return result("ate out a lot", 0, "Your weight went up, but you ate out a lot. Keep the same calories.")
    if change > 0:
        return result("drifting up", -STEP, f"Your weight went up. Eat {STEP} kcal less a day.")
    return result("drifting down", STEP, f"Your weight went down. Eat {STEP} kcal more a day.")
