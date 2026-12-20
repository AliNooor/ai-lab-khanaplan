# KhanaPlan

Plans 7 days of Pakistani home food (21 meals) that meets a calorie and protein target, stays inside the
family's budget and does not repeat too much. When that is impossible, it says which rule is the problem and
what would fix it.

AI Lab course project, solo. Ali Noor Awan, B24S0790CS044.

**Live site:** https://ai-lab-khanaplan.vercel.app

**How this was made:** the code in this repository was written with an AI coding tool (Claude Code) from my
proposal. The app itself does not call any AI service: the planning is done by our own Integer Linear Program.

## Results

`python evaluate.py` tests 100 made-up profiles with a fixed seed. Both planners are judged by the same checker.

| Measure | Target in the proposal | Result |
|---|---|---|
| Plans that pass every rule | 100% | **100%** (careful greedy 73%, plain greedy 0%) |
| Cheaper than the baseline | 10% or more | **5.4% on average, 18.4% at best. Target not met** |
| Different dishes in a week | 12 or more | **12 or more** |
| Time for a plan | under 10 s | **0.7 s on average, 5.2 s at worst**, with other tests running on the same computer |
| "Why no plan?" names the right rule | yes | **20 of 20** planted problems |

- 56 of the 100 profiles have a possible week. The other 44 get a reason.
- The cost is compared on the 41 profiles where the careful greedy planner also passes every rule.
- The saving is below 10% because that baseline is strong: it repairs each day with the cheapest change it can
  find. The plain "cheapest dish" version never passes the rules, so its cost means nothing.
- A second solver (CBC) finds the same cost on all 56 plans.
- Every "lowest budget that works" was tested: that budget gives a plan, and Rs 10 less does not.

## How it works

```
profile -> targets -> day menus -> ILP solver -> calendar -> checker -> plan, cost, shopping list
                                        |
                                     no week -> "why no plan?"
```

| File | Job |
|---|---|
| `khanaplan/targets.py` | Checks the input. Calories (Mifflin-St Jeor) and protein |
| `khanaplan/data.py` | Loads the CSV files with pandas, works out cost and nutrition of each dish |
| `khanaplan/ilp.py` | **The AI part.** Day menus, the ILP in PuLP, and the order of the days |
| `khanaplan/greedy.py` | The baseline |
| `khanaplan/checker.py` | Re-adds every total from the raw recipes |
| `khanaplan/diagnose.py` | "Why no plan?" |
| `khanaplan/weekly_check.py` | Rule-based weekly weight check |
| `khanaplan/planner.py` | Joins the steps, and swaps one meal |
| `khanaplan/crosscheck.py` | Second solver, only for testing |
| `api/index.py` | FastAPI web API |
| `public/` | The website, also used inside the Android app |
| `data/` | Dishes, recipes, prices and nutrition. Sources are in [data/README.md](data/README.md) |

[docs/VIVA.md](docs/VIVA.md) explains the model in simple words, with small changes to practise.

## Run it

Python 3.12 or newer.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt

python main.py --demo                  the sample profile from the proposal
python main.py                         asks the questions
python evaluate.py                     the 100-profile test, about 1 minute
pytest                                 the tests
uvicorn api.index:app                  the website on http://127.0.0.1:8000
```

## What changed from the proposal

- **Solver:** PuLP is the same, but HiGHS solves the model instead of CBC. CBC ignored its time limit on tight weeks.
- **Model:** the first version had one yes/no variable for each day, meal and dish. It did not finish in 8 seconds.
  The ILP now chooses between day menus. `khanaplan/ilp.py` explains why.
- **Screen:** a website instead of Streamlit, because Streamlit does not run on Vercel.
- **Phone app:** the proposal had this under "Won't have". It is the same website inside an Android shell.

## Limits

- Recipe amounts are typical home portions, not weighed in a kitchen.
- 5 of the 36 prices are estimates (`ESTIMATE` in `data/raw/prices.csv`). Gas is not included.
- Everyone in the family gets the same adult plate.
- It is not medical advice, and it does not plan for anyone under 18.
