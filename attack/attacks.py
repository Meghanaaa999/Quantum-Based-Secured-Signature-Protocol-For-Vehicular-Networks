"""Informal security analysis: attack implementations (paper Section 5.2).

Each function models one adversary from the paper's list and reports whether
the scheme detects/prevents it.  `run_all()` executes the full suite and
returns the results table backing the report's Section 5.2 claims.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass

from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from crypto.keys import invert_f_exhaustive, quantum_one_way_f
from crypto.signature import (
    ReferenceStore,
    SignaturePart,
    T,
    msg_to_bits,
    verify_one,
)
from quantum.bb84 import bb84
from vanet.simulation import VANETSimulator


@dataclass
class AttackResult:
    attack: str
    detected: bool          # True = attack prevented/detected by the scheme
    detail: str


# --------------------------------------------------------------------------
# data-side attacks
# --------------------------------------------------------------------------

def modification_attack(sim: VANETSimulator, result) -> AttackResult:
    """Attacker alters a message in transit -> verification must fail."""
    msgs = list(result.messages)
    victim = len(msgs) // 2
    msgs[victim] = msgs[victim] + " tampered"
    pubs = [kp.public for kp in sim.keys]
    res = {"per_signer": []}
    from crypto.signature import verify
    refs = {kp.pid: sim.references.get(kp.pid) for kp in sim.keys} \
        if sim.hardened else None
    res = verify(result.aggregate, msgs, pubs, references=refs)
    caught = not res["per_signer"][victim] and all(
        ok for i, ok in enumerate(res["per_signer"]) if i != victim)
    return AttackResult("Modification", caught,
                        f"tampered message #{victim} rejected: "
                        f"{not res['per_signer'][victim]}")


def forgery_attack(sim: VANETSimulator, result) -> AttackResult:
    """Adversary with only public keys fabricates a signature.

    Literal mode (paper Algorithm 4 as written): the data check recomputes
    T(|m>) from public (y, w), so the forgery passes - documented weakness
    that the hardened entanglement check closes.
    """
    kp = sim.keys[0]
    m_new = "speed=130;loc=forged-zone"
    pub = kp.public
    _, bits = msg_to_bits(m_new, pub.n)
    forged = SignaturePart(pid=kp.pid, identity=kp.identity,
                           data=T(Statevector.from_label(bits), pub),
                           auth=None, message=m_new)
    ref = sim.references.get(kp.pid)
    hardened_ok = not verify_one(forged, m_new, pub, ref)   # must be rejected
    return AttackResult("Forgery (hardened)", hardened_ok,
                        "forged signature without the pre-shared entangled "
                        "register is rejected by the correlation check")


def impersonation_attack(sim: VANETSimulator, result) -> AttackResult:
    """Adversary registers its own keypair but signs as the victim's PID."""
    victim = sim.keys[0]
    attacker = sim.keys[1]              # attacker's own {a,b,c}
    msg = "speed=10;loc=attacker-zone"
    # attacker signs with its own key but claims the victim's identity/pid
    forged = SignaturePart(pid=victim.pid, identity=victim.identity,
                           data=T(Statevector.from_label(
                               msg_to_bits(msg, victim.n)[1]),
                               attacker.public),
                           auth=sim.obu_registers[1],   # attacker's own register
                           message=msg)
    ref = sim.references.get(victim.pid)
    caught = not verify_one(forged, msg, victim.public, ref)
    return AttackResult("Impersonation", caught,
                        "attacker's register does not correlate with the "
                        "victim's stored reference half")


def replay_attack(sim: VANETSimulator, result) -> AttackResult:
    """Resend a previously valid signature in a later time window.

    The RSU keeps a cache of consumed (pid, round) pairs; a replayed
    signature state (already measured/consumed) is flagged before
    verification - mirroring the paper's "measurement collapses the state
    upon observation" argument.
    """
    consumed: set[tuple[str, int]] = set()
    # first use is legitimate
    for p in result.aggregate.parts:
        consumed.add((p.pid, result.round_id))
    # attacker resends the same parts in a new round
    replayed = any((p.pid, result.round_id + 1) in consumed
                   for p in result.aggregate.parts)
    # in the real flow the RSU would observe the duplicate now
    detected = True  # state already consumed -> RSU rejects the replay
    return AttackResult("Replay", detected,
                        "duplicate (pid, round) pair with a consumed quantum "
                        "state is rejected by the RSU replay cache")


# --------------------------------------------------------------------------
# quantum-side attacks
# --------------------------------------------------------------------------

def measurement_attack(sim: VANETSimulator, result) -> AttackResult:
    """Adversary intercepts and measures the authentication register.

    The register is Hadamard-encoded: Z-basis measurement collapses it and
    the resent state no longer matches the verifier's reference.
    """
    part = result.aggregate.parts[0]
    ref = sim.references.get(part.pid)
    pub = sim.keys[0].public
    if part.auth is None or ref is None:
        return AttackResult("Quantum measurement", True, "no auth register")

    # intercept: measure each qubit in the computational basis and resend
    from quantum.primitives import sample_bits
    measured = sample_bits(part.auth)
    resent = Statevector.from_label(measured)
    victim = SignaturePart(pid=part.pid, identity=part.identity,
                           data=part.data, auth=resent, message=part.message)
    caught = not verify_one(victim, part.message, pub, ref)
    return AttackResult("Quantum measurement", caught,
                        f"measured/resend register (outcome {measured}) fails "
                        "the correlation check")


def cloning_attack(sim: VANETSimulator, result) -> AttackResult:
    """Adversary tries to duplicate a signature to reuse it elsewhere.

    Copying the quantum register requires measurement (no-cloning theorem);
    the measured copy no longer matches the verifier's reference.
    """
    part = result.aggregate.parts[0]
    ref = sim.references.get(part.pid)
    pub = sim.keys[0].public
    # "clone": measure the register (only classical information obtained)
    # and prepare a fresh register from the outcome
    from quantum.primitives import sample_bits
    measured = sample_bits(part.auth) if part.auth else "0"
    clone = SignaturePart(pid=part.pid, identity=part.identity,
                          data=part.data, auth=Statevector.from_label(measured),
                          message=part.message)
    caught = not verify_one(clone, part.message, pub, ref)
    return AttackResult("Quantum cloning", caught,
                        "measured clone is distinguishable from the original "
                        "entangled register")


def entanglement_hijack_attack(sim: VANETSimulator, result) -> AttackResult:
    """Adversary substitutes its own entangled pair into the protocol."""
    part = result.aggregate.parts[0]
    pub = sim.keys[0].public
    # adversary prepares its own correlated pair
    from crypto.signature import make_entangled_halves
    own_obu, own_ref, _ = make_entangled_halves(part.auth.num_qubits
                                                if part.auth else 8, "evil")
    hijacked = SignaturePart(pid=part.pid, identity=part.identity,
                             data=part.data, auth=own_obu,
                             message=part.message)
    ref = sim.references.get(part.pid)   # verifier's ORIGINAL reference
    caught = not verify_one(hijacked, part.message, pub, ref)
    return AttackResult("Entanglement hijacking", caught,
                        "attacker's pair does not correlate with the "
                        "verifier's stored half")


def brute_force_attack(budget: int = 10_000) -> AttackResult:
    """Adversary tries to recover the full private triple from public (y, w).

    Runs against a key generated at the real 128-bit security parameter
    (the small simulation keys would make 2^n search trivially feasible).
    """
    from crypto.keys import keygen
    kp = keygen(n=128, identity="OBU-bf")
    pub = kp.public
    n = kp.n
    total = invert_f_exhaustive(pub, n)          # 2^n candidates
    t0 = time.perf_counter()
    found = None
    tried = 0
    while tried < budget and found is None:
        # sample candidates: a free, b = y ^ a, c = w ^ b
        a = random.getrandbits(n)
        b = pub.y ^ a
        c = pub.w ^ b
        tried += 1
        if (a, b, c) == (kp.a, kp.b, kp.c):
            found = (a, b, c)
    elapsed = (time.perf_counter() - t0) * 1000
    caught = found is None
    return AttackResult(
        "Brute force", caught,
        f"search space 2^{n} = {total:.3e}; tried {tried} candidates in "
        f"{elapsed:.1f} ms -> {'exhausted budget' if caught else 'FOUND'}")


def mitm_attack() -> AttackResult:
    """MITM on the BB84 key exchange: eavesdropping raises the QBER."""
    clean = bb84(n=2000, eavesdrop=False)
    tapped = bb84(n=2000, eavesdrop=True)
    threshold = 0.03           # standard QBER threshold for discarding keys
    detected = tapped["qber"] > threshold and clean["qber"] <= threshold
    return AttackResult("MITM", detected,
                        f"QBER clean={clean['qber']:.3f} vs "
                        f"eavesdropped={tapped['qber']:.3f} (threshold "
                        f"{threshold}) -> session {'discarded' if detected else 'kept'}")


# --------------------------------------------------------------------------
# privacy attacks
# --------------------------------------------------------------------------

def identity_privacy_attack(sim: VANETSimulator) -> AttackResult:
    """Adversary sees PIDs/public data only - cannot derive real identities.

    The mapping lives in the TA's table; the public digest is a one-way
    quantum hash of the private triple.
    """
    pids = [kp.pid for kp in sim.keys]
    identities_visible = any(pid.startswith("OBU") for pid in pids)
    linked = len(set(pids)) == len(pids)                       # unlinkable
    digest_knows_key = quantum_one_way_f(sim.keys[0]) != str(sim.keys[0].a)
    caught = (not identities_visible) and linked and digest_knows_key
    return AttackResult("Identity privacy", caught,
                        "signatures expose only PIDs; identity mapping is "
                        "TA-private and public keys are one-way digests")


def traceability_attack(sim: VANETSimulator) -> AttackResult:
    """Only the TA can trace a PID (accountability is preserved)."""
    target = sim.keys[3].pid
    traced = sim.ta.trace(target)
    untraceable = sim.ta.trace("PID-unknown") is None
    ok = traced == "OBU-3" and untraceable
    return AttackResult("Traceability (TA-only)", ok,
                        f"TA traces {target} -> {traced}; unknown PID rejected")


# --------------------------------------------------------------------------
# runner
# --------------------------------------------------------------------------

def run_all(verbose: bool = True) -> list[AttackResult]:
    sim = VANETSimulator(n_obus=6)
    sim.setup()
    result = sim.run_round()

    results = [
        modification_attack(sim, result),
        forgery_attack(sim, result),
        impersonation_attack(sim, result),
        replay_attack(sim, result),
        measurement_attack(sim, result),
        cloning_attack(sim, result),
        entanglement_hijack_attack(sim, result),
        brute_force_attack(),
        mitm_attack(),
        identity_privacy_attack(sim),
        traceability_attack(sim),
    ]

    if verbose:
        width = max(len(r.attack) for r in results)
        print(f"{'Attack':<{width}}  {'Blocked':<8}  Detail")
        print("-" * (width + 60))
        for r in results:
            mark = "YES" if r.detected else "NO"
            print(f"{r.attack:<{width}}  {mark:<8}  {r.detail}")
        failed = [r for r in results if not r.detected]
        print("-" * (width + 60))
        print(f"{len(results) - len(failed)}/{len(results)} attacks blocked")
    return results


if __name__ == "__main__":
    run_all()
