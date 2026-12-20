"""Turns a profile into daily calorie and protein targets.

Calories: Mifflin-St Jeor formula x activity, then a change for the goal.
Protein:  grams per kg of body weight, by goal.
"""
from __future__ import annotations

from .models import Profile, Targets

ACTIVITY = {"low": 1.2, "light": 1.375, "medium": 1.55, "high": 1.725}
GOAL_KCAL = {"lose": -500, "maintain": 0, "gain": 300}
GOAL_PROTEIN = {"lose": 1.2, "maintain": 1.0, "gain": 1.4}  # g per kg body weight
SAFE_PROTEIN = 0.8                                           # g per kg, the adult minimum (RDA)
KCAL_FLOOR = {"female": 1200, "male": 1500}                  # never plan less than this
KCAL_BAND = 0.07                                             # each day within 7% of the target
DIETS = ("any", "egg", "veg")


class ProfileError(ValueError):
    """The user typed something we cannot plan for. The message is shown to them."""


def read_number(value, label: str, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ProfileError(f"{label} must be a number.") from None
    if not low <= number <= high:  # also catches NaN, because NaN comparisons are False
        raise ProfileError(f"{label} must be between {low:g} and {high:g}.")
    return number


def read_whole(value, label: str, low: int, high: int) -> int:
    number = read_number(value, label, low, high)
    if number != int(number):
        raise ProfileError(f"{label} must be a whole number.")
    return int(number)


def read_choice(value, label: str, options) -> str:
    text = str(value).strip().lower()
    if text not in options:
        raise ProfileError(f"{label} must be one of: {', '.join(options)}.")
    return text


def read_ids(value, label: str, known=None) -> tuple[str, ...]:
    """A list of ids, or text with commas. Repeats are removed."""
    value = value or []
    if isinstance(value, str):
        value = [part.strip() for part in value.split(",") if part.strip()]
    if not isinstance(value, (list, tuple)):
        raise ProfileError(f"{label} must be a list.")
    ids = tuple(dict.fromkeys(str(item) for item in value))
    unknown = [i for i in ids if known is not None and i not in known]
    if unknown:
        raise ProfileError(f"{label}: '{unknown[0][:40]}' is not in the list.")
    return ids


def validate_profile(raw: dict, known_ingredients=None, known_dishes=None) -> Profile:
    """Build a Profile from untrusted input, or raise ProfileError with a clear message."""
    profile = Profile(
        sex=read_choice(raw.get("sex"), "Sex", KCAL_FLOOR),
        age=read_whole(raw.get("age"), "Age", 18, 80),
        weight_kg=read_number(raw.get("weight_kg"), "Weight (kg)", 35, 200),
        height_cm=read_number(raw.get("height_cm"), "Height (cm)", 130, 215),
        activity=read_choice(raw.get("activity"), "Activity", ACTIVITY),
        goal=read_choice(raw.get("goal"), "Goal", GOAL_KCAL),
        family_size=read_whole(raw.get("family_size"), "Family size", 1, 15),
        budget_per_person=read_number(raw.get("budget_per_person"), "Weekly budget per person", 100, 100000),
        diet=read_choice(raw.get("diet", "any"), "Diet", DIETS),
        avoid=read_ids(raw.get("avoid"), "Foods to avoid", known_ingredients),
        skip_dishes=read_ids(raw.get("skip_dishes"), "Dishes to skip", known_dishes),
        leftovers=read_whole(raw.get("leftovers", 0), "Leftover lunches", 0, 3),
        protein_goal=None if raw.get("protein_goal") is None else read_whole(
            raw["protein_goal"], "Protein target (g)", 20, 300),
    )
    if profile.goal == "lose" and bmi(profile) < 18.5:
        raise ProfileError("Your weight is already low for your height. Please choose maintain or gain.")
    if profile.protein_goal is not None and profile.protein_goal < lowest_safe_protein(profile):
        raise ProfileError(f"Protein cannot go below {lowest_safe_protein(profile)} g a day for your weight.")
    return profile


def bmi(profile: Profile) -> float:
    return profile.weight_kg / (profile.height_cm / 100) ** 2


def protein_weight(profile: Profile) -> float:
    """Extra body fat does not need extra protein, so weight is capped at BMI 27."""
    return min(profile.weight_kg, 27 * (profile.height_cm / 100) ** 2)


def lowest_safe_protein(profile: Profile) -> int:
    return round(protein_weight(profile) * SAFE_PROTEIN)


def make_targets(profile: Profile, adjust_kcal: int = 0) -> Targets:
    """Daily targets for one adult. adjust_kcal comes from the weekly weight check."""
    bmr = 10 * profile.weight_kg + 6.25 * profile.height_cm - 5 * profile.age
    bmr += 5 if profile.sex == "male" else -161
    kcal = bmr * ACTIVITY[profile.activity] + GOAL_KCAL[profile.goal] + adjust_kcal
    kcal = int(round(max(kcal, KCAL_FLOOR[profile.sex]) / 10) * 10)

    protein = profile.protein_goal or round(protein_weight(profile) * GOAL_PROTEIN[profile.goal])

    # 2,000 kcal is a normal plate. Others get a bigger or smaller one, not only more or less roti.
    serving = round(min(1.6, max(0.6, kcal / 2000)), 1)
    return Targets(kcal, kcal * (1 - KCAL_BAND), kcal * (1 + KCAL_BAND), protein, serving)
