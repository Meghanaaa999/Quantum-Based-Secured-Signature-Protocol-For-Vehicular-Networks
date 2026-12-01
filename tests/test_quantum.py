"""Tests for the quantum primitives (paper Section 3)."""

import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from quantum.bb84 import bb84
from quantum.primitives import (
    bell_pair,
    encode_private_key_state,
    fidelity,
    make_bell_circuit,
    sample_bits,
    swap_test,
    zero_state,
)
from quantum.teleportation import (
    decompose_product,
    teleport,
    teleport_branches,
    teleport_register,
)


# --------------------------------------------------------------------------
# qubits, gates, key encoding (Sec. 3.1-3.2)
# --------------------------------------------------------------------------

def test_zero_state():
    assert np.allclose(zero_state().data, [1, 0])


def test_private_key_state_encoding():
    # X^a Z^b X^c |0>
    assert fidelity(encode_private_key_state(0, 0, 0), zero_state()) == 1.0
    # X|0> = |1>
    assert fidelity(encode_private_key_state(1, 0, 0),
                    Statevector.from_label("1")) == 1.0
    # Z|0> = |0> (phase only)
    assert fidelity(encode_private_key_state(0, 1, 0), zero_state()) == 1.0
    # X Z X |0> = X Z |1> = X(-|1>) = -|0>  (global phase)
    assert fidelity(encode_private_key_state(1, 1, 1), zero_state()) == 1.0


def test_pauli_self_inverse():
    psi = Statevector([0.6, 0.8])
    for gate in ("x", "z"):
        qc = __import__("qiskit").QuantumCircuit(1)
        getattr(qc, gate)(0)
        twice = psi.evolve(qc).evolve(qc)
        assert fidelity(twice, psi) == pytest.approx(1.0)


# --------------------------------------------------------------------------
# entanglement (Sec. 3.4)
# --------------------------------------------------------------------------

def test_bell_state_is_entangled():
    """A Bell pair's single-qubit reductions are maximally mixed."""
    from qiskit.quantum_info import partial_trace
    phi = bell_pair("phi+")
    rho_a = partial_trace(phi, [1])
    m = rho_a.data
    # purity of a maximally mixed qubit = 1/2
    assert np.real(np.trace(m @ m)) == pytest.approx(0.5)


def test_bell_circuit_matches_statevector():
    qc = make_bell_circuit("phi+")
    sv = Statevector.from_instruction(qc)
    assert fidelity(sv, bell_pair("phi+")) == pytest.approx(1.0)


# --------------------------------------------------------------------------
# teleportation (Sec. 3.6)
# --------------------------------------------------------------------------

@pytest.mark.parametrize("label", ["0", "1"])
def test_teleport_basis_states(label):
    psi = Statevector.from_label(label)
    state, fid = teleport(psi)
    assert fid == pytest.approx(1.0)


def test_teleport_superposition_all_branches():
    psi = Statevector([1 / np.sqrt(2), 1j / np.sqrt(2)])
    branches = teleport_branches(psi)
    assert len(branches) == 4
    for state in branches.values():
        assert fidelity(psi, state) == pytest.approx(1.0)


def test_teleport_register_roundtrip():
    reg = Statevector.from_label("10110010")
    out, fid = teleport_register(reg)
    assert fid == pytest.approx(1.0)
    assert fidelity(out, reg) == pytest.approx(1.0)


def test_decompose_rejects_entangled_state():
    with pytest.raises(ValueError):
        decompose_product(bell_pair("phi+"))


# --------------------------------------------------------------------------
# measurement & comparison (Sec. 3.8)
# --------------------------------------------------------------------------

def test_sampling_deterministic_state():
    sv = Statevector.from_label("101")
    assert sample_bits(sv) == "101"


def test_swap_test_identical_vs_orthogonal():
    z, one = zero_state(), Statevector.from_label("1")
    assert swap_test(z, z) == pytest.approx(1.0)
    assert swap_test(z, one) == pytest.approx(0.5)   # (1 + F)/2, F = 0


def test_fidelity_bounds():
    a, b = zero_state(), Statevector.from_label("1")
    assert fidelity(a, a) == pytest.approx(1.0)
    assert fidelity(a, b) == pytest.approx(0.0)


# --------------------------------------------------------------------------
# BB84 (Sec. 6.3)
# --------------------------------------------------------------------------

def test_bb84_clean_channel_no_errors():
    r = bb84(n=500)
    assert r["qber"] == 0.0
    assert r["sifted_key"] == r["bob_key"]
    assert 0.3 < r["sift_rate"] < 0.7     # ~50% basis agreement


def test_bb84_eavesdropping_raises_qber():
    r = bb84(n=4000, eavesdrop=True, eve_fraction=0.41)
    assert r["qber"] > 0.03               # above the standard threshold


def test_bb84_efficiency_near_half():
    rates = [bb84(n=1000)["sift_rate"] for _ in range(10)]
    assert 0.45 < sum(rates) / len(rates) < 0.55
