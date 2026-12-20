"""The plain data objects that every other module passes around."""
from __future__ import annotations

from dataclasses import dataclass

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
SLOTS = ["breakfast", "lunch", "dinner"]


@dataclass(frozen=True)
class Ingredient:
    id: str
    name: str
    price_per_kg: float
    kcal: float          # per 100 g of the edible part
    protein: float       # per 100 g of the edible part
    edible_share: float  # bones and peels are bought but not eaten


@dataclass(frozen=True)
class Dish:
    id: str
    name: str
    side: str
    slots: tuple[str, ...]
    serve_with: str               # "roti", "chawal" or "none"
    diet: str                     # "veg", "egg" or "meat"
    recipe: dict[str, float]      # ingredient id -> grams bought for 1 serving
    cost: float                   # rupees for 1 serving, without roti
    kcal: float
    protein: float

    @property
    def takes_roti(self) -> bool:
        return self.serve_with == "roti"


@dataclass(frozen=True)
class Roti:
    cost: float
    kcal: float
    protein: float


@dataclass(frozen=True)
class Catalog:
    ingredients: dict[str, Ingredient]
    dishes: dict[str, Dish]
    roti: Roti


@dataclass(frozen=True)
class Profile:
    """What the user tells us. Values are checked by targets.validate_profile."""
    sex: str                      # "male" or "female"
    age: int
    weight_kg: float
    height_cm: float
    activity: str                 # key of targets.ACTIVITY
    goal: str                     # "lose", "maintain" or "gain"
    family_size: int
    budget_per_person: float      # rupees for 1 week
    diet: str = "any"             # "any", "egg" (no meat) or "veg"
    avoid: tuple[str, ...] = ()   # ingredient ids the family does not eat
    skip_dishes: tuple[str, ...] = ()  # dish ids the user rejected
    leftovers: int = 0            # lunches that reuse last night's dinner
    protein_goal: int | None = None  # set when the user accepts a lower protein target


@dataclass(frozen=True)
class Targets:
    kcal: int
    kcal_low: float
    kcal_high: float
    protein: int
    serving: float                # 1.0 = a normal plate, 1.2 = a bigger plate


@dataclass(frozen=True)
class Rules:
    """Rules of the week. diagnose.py switches them off one at a time."""
    max_repeats: int = 2
    min_distinct: int = 12
    max_roti: int = 4
    use_budget: bool = True
    use_calories: bool = True
    use_protein: bool = True


@dataclass(frozen=True)
class Meal:
    dish_id: str
    roti: int = 0


@dataclass
class Plan:
    """week[day][slot] is a Meal. The cost is for ONE person."""
    week: list[dict[str, Meal]]
    cost: float = 0.0
    solver: str = ""
    seconds: float = 0.0


@dataclass
class NoPlan:
    """The honest answer when the rules cannot all be met."""
    rule: str                     # "budget", "protein", "calories", "variety", "food choices"...
    message: str
    lowest_budget: int | None = None
    highest_protein: int | None = None
