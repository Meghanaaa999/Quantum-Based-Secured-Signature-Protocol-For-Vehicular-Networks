"""Tests for the cost model and comparison tables (Section 6)."""

from analysis.costs import (
    COMM_BYTES,
    COST,
    SCHEMES,
    aggregate_cost,
    sign_cost,
    verify_cost,
)


def test_primitive_constants_match_paper():
    assert COST["th"] == 0.0083
    assert COST["tm"] == 0.0032
    assert COST["ta"] == 0.0012
    assert COST["tb"] == 0.031
    assert COST["tq"] == 0.002
    assert COST["tu"] == 0.001
    assert COST["tqh"] == 0.015
    assert COST["tcmp"] == 0.020


def test_proposed_verify_cost():
    # 2*tq + 2*tu + tcmp = 0.004 + 0.002 + 0.020 = 0.026 ms
    assert abs(verify_cost("Proposed") - 0.026) < 1e-9


def test_proposed_sign_cost_formula():
    # 5*tu + 2*tq + tqh = 0.005 + 0.004 + 0.015 = 0.024 ms
    # (the paper states 0.027 ms - documented deviation, REPORT.md §5)
    assert abs(sign_cost("Proposed") - 0.024) < 1e-12


def test_aggregate_scales_linearly():
    a1 = aggregate_cost("Proposed", 1)
    a10 = aggregate_cost("Proposed", 10)
    assert abs(a10 - 10 * a1) < 1e-12


def test_proposed_cheapest_for_100_signers():
    costs = {s: aggregate_cost(s, 100) for s in SCHEMES}
    assert costs["Proposed"] == min(costs.values())


def test_communication_table3_values():
    assert COMM_BYTES["Wang"] == 3392
    assert COMM_BYTES["Proposed"] == 778
    assert min(COMM_BYTES.values()) == COMM_BYTES["Proposed"]


def test_reduction_vs_wang_matches_paper_4239():
    total = sign_cost("Wang") + verify_cost("Wang")
    stated = 0.053                     # paper's stated proposed total
    assert round((total - stated) / total * 100, 2) == 42.39
