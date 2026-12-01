"""End-to-end correctness tests for Algorithms 1-4 (paper Sections 4-5.1)."""

import numpy as np
import pytest
from qiskit.quantum_info import Statevector

from crypto import (
    aggregate,
    keygen,
    make_entangled_halves,
    msg_to_bits,
    sign,
    verify,
)
from crypto.keys import invert_f_exhaustive, quantum_one_way_f
from crypto.signature import (
    ReferenceStore,
    T,
    T_inverse,
    verify_one,
)
from quantum.primitives import fidelity


@pytest.fixture()
def setup_small():
    """3 OBUs with entanglement registers."""
    pa_keys, regs, store = [], [], ReferenceStore()
    from crypto.pseudonym import PseudonymAuthority
    pa = PseudonymAuthority()
    for i in range(3):
        kp = keygen(n=8, identity=f"OBU-{i}")
        kp.pid = pa.issue(f"OBU-{i}", 1)
        obu_reg, ref, joint = make_entangled_halves(8, kp.pid)
        store.put(kp.pid, ref)
        pa_keys.append(kp)
        regs.append(obu_reg)
    return pa_keys, regs, store


# --------------------------------------------------------------------------
# Algorithm 1: setup
# --------------------------------------------------------------------------

def test_keygen_distinct_keys():
    keys = [keygen(n=16) for _ in range(5)]
    triples = {(k.a, k.b, k.c) for k in keys}
    assert len(triples) == 5


def test_public_key_is_deterministic():
    kp = keygen(n=16)
    assert quantum_one_way_f(kp) == quantum_one_way_f(kp)


def test_entangled_registers_correlate(setup_small):
    keys, regs, store = setup_small
    for kp, reg in zip(keys, regs):
        assert fidelity(reg, store.get(kp.pid)) == pytest.approx(1.0)


# --------------------------------------------------------------------------
# Section 5.1 correctness: T^-1(T(|m>)) = |m>
# --------------------------------------------------------------------------

def test_inverse_recovers_message():
    kp = keygen(n=8)
    for msg in ["speed=50;loc=A", "speed=0;loc=B", "x"]:
        _, bits = msg_to_bits(msg, 8)
        m = Statevector.from_label(bits)
        s = T(m, kp.public)
        assert fidelity(T_inverse(s, kp.public), m) == pytest.approx(1.0)


def test_key_components_xor_relations():
    kp = keygen(n=16)
    assert kp.y == (kp.a ^ kp.b)
    assert kp.w == (kp.b ^ kp.c)


def test_inverting_f_needs_exponential_search():
    kp = keygen(n=16)
    assert invert_f_exhaustive(kp.public, 16) == 1 << 16


# --------------------------------------------------------------------------
# Algorithms 2-4: honest flow
# --------------------------------------------------------------------------

def test_honest_sign_and_verify_literal(setup_small):
    keys, regs, store = setup_small
    msgs = ["speed=1;loc=A", "speed=2;loc=B", "speed=3;loc=C"]
    parts = [sign(kp, m, hardened=False)
             for kp, m in zip(keys, msgs)]
    agg = aggregate(parts)
    pubs = [kp.public for kp in keys]
    res = verify(agg, msgs, pubs, references=None)
    assert res["valid"]


def test_honest_sign_and_verify_hardened(setup_small):
    keys, regs, store = setup_small
    msgs = ["speed=1;loc=A", "speed=2;loc=B", "speed=3;loc=C"]
    parts = [sign(kp, m, hardened=True, obu_half=reg)
             for kp, reg, m in zip(keys, regs, msgs)]
    agg = aggregate(parts)
    pubs = [kp.public for kp in keys]
    refs = {kp.pid: store.get(kp.pid) for kp in keys}
    res = verify(agg, msgs, pubs, references=refs)
    assert res["valid"] and all(res["per_signer"])


def test_tampered_message_rejected(setup_small):
    keys, regs, store = setup_small
    msgs = ["speed=1;loc=A", "speed=2;loc=B", "speed=3;loc=C"]
    parts = [sign(kp, m, hardened=False)
             for kp, m in zip(keys, msgs)]
    agg = aggregate(parts)
    pubs = [kp.public for kp in keys]
    bad = list(msgs)
    bad[1] = "speed=99;loc=B"
    res = verify(agg, bad, pubs, references=None)
    assert not res["valid"]
    assert res["per_signer"][1] is False
    assert res["per_signer"][0] is True and res["per_signer"][2] is True


def test_wrong_public_key_rejected(setup_small):
    keys, regs, store = setup_small
    msgs = ["speed=1;loc=A", "speed=2;loc=B", "speed=3;loc=C"]
    parts = [sign(kp, m, hardened=False)
             for kp, m in zip(keys, msgs)]
    agg = aggregate(parts)
    pubs = [kp.public for kp in keys]
    pubs[0] = keys[1].public          # swap keys -> mismatch
    res = verify(agg, msgs, pubs, references=None)
    assert not res["valid"]
    assert res["per_signer"][0] is False


def test_aggregate_is_structural_tensor_product(setup_small):
    keys, regs, store = setup_small
    parts = [sign(kp, "m", hardened=False) for kp in keys]
    agg = aggregate(parts)
    assert agg.size == len(parts)
    # the k-factor tensor product has the combined Hilbert-space dimension
    total_qubits = sum(p.data.num_qubits for p in agg.parts)
    assert total_qubits == 3 * keys[0].n
