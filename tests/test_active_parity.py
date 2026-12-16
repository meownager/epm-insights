"""Spreadsheet parity test (docs/active-projects-spec.md, Definition of done).

Spreadsheet method: 14-day window for time and expenses, pending COs counted as
budget, runout = as_of + floor((budget + pending - spent) / weekly_burn * 7) days.

Fixture, as of 2026-03-01 (window = 2026-02-16..2026-03-01):
  approved budget 100,000 + pending CO 20,000 = 120,000
  spent 32,000 = 12,000 time + 8,000 expense (January) + 10,000 time + 2,000 expense (window)
  weekly burn = (10,000 + 2,000) / 2 = 6,000
  runout = 2026-03-01 + floor(88,000 / 6,000 * 7) = + 102 days = 2026-06-11
"""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from active_project_health import assess_project

BASE = {"window": {"pct": 0.25, "min_days": 3, "max_days": 28},
        "red_line": {"pct": 0.10, "min_days": 1}}
PARITY = {**BASE, "window": {**BASE["window"], "fixed_days": 14},
          "expense_burn": "window", "pending_co_as_budget": True}
PROJECT = {"project_id": "20001-F", "billing_type": "fixed_fee",
           "planned_start": "2025-12-21", "planned_end": "2026-06-30"}
SPREADSHEET_RUNOUT = pd.Timestamp("2026-06-11")


def _tx():
    rows = [
        ("2025-12-21", "budget", 100000, True),
        ("2026-02-10", "change_order", 20000, False),
        ("2026-01-10", "expense", 8000, None),
        ("2026-01-15", "time", 12000, None),
        ("2026-02-20", "expense", 2000, None),
        ("2026-02-22", "time", 5000, None),
        ("2026-03-01", "time", 5000, None),
        ("2026-03-05", "time", 50000, None),
    ]
    df = pd.DataFrame(rows, columns=["date", "kind", "amount", "approved"])
    df["project_id"] = PROJECT["project_id"]
    return df


@pytest.fixture
def parity():
    return assess_project(PROJECT, _tx(), None, PARITY, "2026-03-01")


def test_parity_runout_matches_spreadsheet_to_the_day(parity):
    assert parity["runout_date"] == SPREADSHEET_RUNOUT


def test_parity_intermediates(parity):
    assert parity["window_days"] == 14
    assert parity["budget_basis"] == 120000
    assert parity["spent_to_date"] == 32000
    assert parity["remaining"] == 88000
    assert parity["time_burn_wk"] == 5000
    assert parity["expense_burn_wk"] == 1000
    assert parity["weekly_burn"] == 6000
    assert parity["runout_if_pending_approved"] is None


def test_default_settings_differ_from_spreadsheet():
    r = assess_project(PROJECT, _tx(), None, BASE, "2026-03-01")
    assert r["budget_basis"] == 100000
    assert r["runout_if_pending_approved"] is not None
    assert r["runout_date"] != SPREADSHEET_RUNOUT
