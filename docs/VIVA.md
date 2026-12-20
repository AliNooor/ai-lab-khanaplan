# Viva guide

Read this with the code open. Being able to change the code matters more than remembering this page.

## The idea in one minute

A week has 21 meals and 30 dishes, so there are far too many weeks to try. The rules also fight each other: cheap
food is often low in protein. An **Integer Linear Program** describes the problem with whole-number variables, a
cost to make small, and rules written as linear equations. A solver then finds the cheapest week, and can
**prove** that nothing cheaper exists or that no week is possible.

This is search, which is a classic AI topic. The solver uses *branch and bound*: it first allows fractions ("half a day of karahi"), which
is quick to solve and gives a cost that no real plan can beat. Then it splits a fraction into two cases (0 or 1)
and drops every branch that is already worse than the best week found.

## The model (`khanaplan/ilp.py`)

1. **Day menus.** A day is 1 breakfast, 2 mains and some rotis. Calories and protein are rules about one day, so Python tests
   them first and keeps the fewest rotis that pass.
2. **ILP.** `z[m]` is how many days use menu `m`.
   - Make small: `sum(cost[m] * z[m])`
   - `sum(z) = 7`
   - for each dish: the menus that contain it are used at most 2 times
   - `y[i] <= uses of dish i` and `sum(y) >= 12`
   - `sum(cost * z) <= budget`
3. **Calendar.** Tries all 5,040 orders of 7 days to keep repeats apart or to place leftovers.

## Questions you should expect

**Why not one variable for each day, meal and dish?** That was version one. If you swap Monday and Tuesday the plan costs the same, so
the solver kept checking copies of the same week and ran out of time. Day menus have no day number, so the copies are gone.

**Why is it AI and not if/else?** No line of code says what to cook. We only describe the rules and the goal, and the search finds the answer.

**What is the baseline?** Greedy: take the cheapest dish each time, then repair the day. It fails the rules for
27% of people because it uses up the good cheap protein dishes early in the week and cannot go back.

**Your target was 10% cheaper. Did you reach it?** No, 5.4%. The baseline is stronger than the one in the proposal. The
bigger win is that every ILP plan passes the rules. Saying this openly is better than choosing a weaker baseline.

**How do you know the solver is right?** Three ways: `checker.py` adds everything again from the raw recipes, CBC gives the same
cost on all 56 plans, and one test compares the ILP with trying every possible week on a small problem.

**How does "why no plan?" work?** It removes one rule at a time and solves again. If a week appears, that rule was the problem. Without
the budget rule, the cost of the cheapest week is exactly the lowest budget that works.

**Why Mifflin-St Jeor?** It is a common formula for resting calories. Activity multiplies it, and the goal adds or removes calories.

**Is your data correct?** Prices are official for 31 of 36 items. Recipe amounts are typical portions, and that is the weakest part.

## Practise these changes

Run `python main.py --demo` before and after each one.

| Change | Where |
|---|---|
| Allow a dish 3 times a week | `max_repeats` in `models.py` |
| Ask for 14 different dishes | `min_distinct` in `models.py` |
| Make the calorie range 10% | `KCAL_BAND` in `targets.py` |
| Make atta 20% dearer | `atta` row in `data/raw/prices.csv` |
| Add a new dish | one row in `dishes.csv`, its rows in `dish_ingredients.csv` |
| At most 2 beef dinners a week | new rule in `build_problem`, see below |
| Highest protein instead of lowest cost | the objective in `build_problem` |

A new rule, at most 2 days with beef:

```python
beef = [n for n, menu in enumerate(menus) if {"beef_nihari", "aloo_gosht"} & set(menu.dishes)]
problem += pulp.lpSum(z[n] for n in beef) <= 2
```
