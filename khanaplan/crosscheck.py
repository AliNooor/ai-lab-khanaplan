"""Solves the same ILP with a second solver, CBC, to confirm the cost. Only for testing.

CBC runs as its own program with a hard time limit, because it can hang on tight weeks.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

import pulp

from .ilp import build_problem, make_day_menus
from .models import Catalog, Profile, Rules, Targets


def cbc_cost(catalog: Catalog, profile: Profile, targets: Targets, rules: Rules = Rules(),
             seconds: int = 10) -> float | None:
    """Cheapest weekly cost according to CBC. None when CBC gives no proven answer in time."""
    menus = make_day_menus(catalog, profile, targets, rules)
    problem, _ = build_problem(menus, profile, rules)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        model = Path(folder) / "week.mps"
        problem.writeMPS(str(model))
        try:
            run = subprocess.run([pulp.COIN_CMD().path, str(model), "-ratio", "0", "-solve", "-quit"],
                                 capture_output=True, text=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            return None
    found = re.search(r"Objective value:\s+([\d.]+)", run.stdout)
    return float(found.group(1)) if found and "Optimal solution found" in run.stdout else None
