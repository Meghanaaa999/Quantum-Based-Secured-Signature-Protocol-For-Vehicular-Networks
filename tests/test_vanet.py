"""Tests for the VANET system simulation (Sections 3.9-4)."""

from vanet.simulation import VANETSimulator, quick_demo


def test_quick_demo_valid():
    res = quick_demo()
    assert res.valid
    assert res.n_obus == 10
    assert res.signature_size == 10


def test_round_flow_timings():
    sim = VANETSimulator(n_obus=5)
    setup_ms = sim.setup()
    res = sim.run_round()
    assert res.setup_time_ms > 0
    assert setup_ms == res.setup_time_ms
    assert len(res.sign_times_ms) == 5
    assert all(t >= 0 for t in res.sign_times_ms)
    assert res.aggregate_time_ms >= 0
    assert res.verify_time_ms >= 0


def test_multiple_rounds_stable():
    sim = VANETSimulator(n_obus=6)
    sim.setup()
    for r in range(1, 4):
        res = sim.run_round(round_id=r)
        assert res.valid, f"round {r} failed"


def test_pids_unique_per_round_setup():
    sim = VANETSimulator(n_obus=8)
    sim.setup(epoch=1)
    pids_r1 = [k.pid for k in sim.keys]
    sim.setup(epoch=2)
    pids_r2 = [k.pid for k in sim.keys]
    assert len(set(pids_r1)) == 8
    # different epoch -> different pseudo-identities for the same vehicles
    assert set(pids_r1).isdisjoint(set(pids_r2))


def test_traceability_of_all_obus():
    sim = VANETSimulator(n_obus=4)
    sim.setup()
    for i, kp in enumerate(sim.keys):
        assert sim.ta.trace(kp.pid) == f"OBU-{i}"
