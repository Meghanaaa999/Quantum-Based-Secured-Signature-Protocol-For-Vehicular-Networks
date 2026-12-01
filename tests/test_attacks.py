"""Regression tests for the informal security analysis (Section 5.2).

Every attack in the paper's list must be blocked by the (hardened) scheme.
"""

import pytest

from attack.attacks import (
    brute_force_attack,
    identity_privacy_attack,
    mitm_attack,
    run_all,
    traceability_attack,
)
from vanet.simulation import VANETSimulator


@pytest.fixture(scope="module")
def sim_and_round():
    sim = VANETSimulator(n_obus=6)
    sim.setup()
    return sim, sim.run_round()


def test_all_attacks_blocked(sim_and_round):
    results = run_all(verbose=False)
    blocked = {r.attack: r.detected for r in results}
    failed = [name for name, ok in blocked.items() if not ok]
    assert not failed, f"attacks not blocked: {failed}"
    assert len(results) == 11


def test_mitm_detection(sim_and_round):
    r = mitm_attack()
    assert r.detected


def test_brute_force_needs_exponential_search():
    r = brute_force_attack(budget=5000)
    assert r.detected   # not found within budget at n=128


def test_privacy_and_traceability(sim_and_round):
    sim, _ = sim_and_round
    assert identity_privacy_attack(sim).detected
    assert traceability_attack(sim).detected
