"""Algorithms 2-4: signing, aggregation, verification (paper Section 4).

Signing (Algorithm 2)
    |S_i> = T_i(|m_i>) = F(w_i) . E(y_i) |m_i>
    plus (hardened) an authentication qubit register: one half of the
    Bell pairs pre-shared between TA/RSU and the OBU (paper Section 3.4).

Aggregation (Algorithm 3)
    |S_agg> = tensor_i |S_i>
    The aggregate is held structurally as a tuple of per-signer factors -
    mathematically identical to the tensor product, but avoiding a single
    2^(k*n)-dimensional vector for large k.  The verifier applies T_i^-1 to
    "the corresponding portion of the aggregate" (Algorithm 4, line 2),
    i.e. operates factor-wise anyway.

Verification (Algorithm 4)
    for each i:  T_i^-1(|S_i>) ?= |m_i>       (literal check, public keys)
    hardened:    received auth register must be maximally entangled with
                 the verifier's stored reference halves (swap-test cost
                 t_cmp); forged/impersonated signatures fail here.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from crypto.keys import KeyPair, PublicKey, quantum_one_way_f
from quantum.primitives import fidelity, swap_test


# --------------------------------------------------------------------------
# message helpers
# --------------------------------------------------------------------------

def msg_to_bits(message: str | bytes, n: int) -> tuple[int, str]:
    """Encode a vehicular message (location/speed/traffic string) as n bits."""
    if isinstance(message, str):
        message = message.encode()
    h = hashlib_sha256_bits(message, n)
    return h, format(h, f"0{n}b")


def hashlib_sha256_bits(data: bytes, n: int) -> int:
    import hashlib
    need = (n + 7) // 8
    digest = hashlib.sha256(data).digest()
    while len(digest) < need:
        digest += hashlib.sha256(digest).digest()
    return int.from_bytes(digest[:need], "big") & ((1 << n) - 1)


# --------------------------------------------------------------------------
# gate families E and F (concrete instantiation of T_i)
# --------------------------------------------------------------------------

def _bits_le(x: int, n: int) -> list[int]:
    return [(x >> j) & 1 for j in range(n)]


def apply_E(sv: Statevector, y: int) -> Statevector:
    """E(y) = tensor_j X^{y_j}  -- Pauli bit flips (cost t_q per CNOT/X)."""
    n = sv.num_qubits
    qc = QuantumCircuit(n)
    for j, bit in enumerate(_bits_le(y, n)):
        if bit:
            qc.x(j)
    return sv.evolve(qc)


def apply_F(sv: Statevector, w: int) -> Statevector:
    """F(w) = tensor_j Z^{w_j}  -- Pauli phase flips (cost t_u)."""
    n = sv.num_qubits
    qc = QuantumCircuit(n)
    for j, bit in enumerate(_bits_le(w, n)):
        if bit:
            qc.z(j)
    return sv.evolve(qc)


def T(sv: Statevector, pub: PublicKey) -> Statevector:
    """T_i(|m>) = F(w) . E(y) |m>."""
    return apply_F(apply_E(sv, pub.y), pub.w)


def T_inverse(sv: Statevector, pub: PublicKey) -> Statevector:
    """T_i^-1 = E(y) . F(w)  (both Pauli families are self-inverse)."""
    return apply_E(apply_F(sv, pub.w), pub.y)


# --------------------------------------------------------------------------
# signatures & aggregation
# --------------------------------------------------------------------------

@dataclass
class SignaturePart:
    """One OBU's signature: data register |S_i> (+ optional auth register)."""

    pid: str
    identity: str
    data: Statevector                 # |S_i> over n qubits
    auth: Statevector | None = None   # teleported half of the Bell pair
    message: str = ""


@dataclass
class AggregateSignature:
    """|S_agg> = tensor_i |S_i>  (structural tensor product of factors)."""

    parts: list[SignaturePart]

    @property
    def size(self) -> int:
        return len(self.parts)


@dataclass
class ReferenceStore:
    """Verifier's reference register from the pre-shared Bell pairs.

    Populated during setup (Algorithm 1) - the private verification resource
    that makes hardened verification possible: an adversary without the
    OBU's entangled half cannot produce a register that passes the
    correlation check (no-cloning).
    """

    halves: dict[str, Statevector] = field(default_factory=dict)

    def put(self, pid: str, ref: Statevector) -> None:
        self.halves[pid] = ref

    def get(self, pid: str) -> Statevector | None:
        return self.halves.get(pid)


def make_entangled_halves(n_auth: int, pid: str
                          ) -> tuple[Statevector, Statevector, Statevector]:
    """Setup: create n_auth Bell pairs and correlate the two parties.

    Returns (obu_register, verifier_reference, joint |Phi+>^n).

    Simulation model (documented): an individual half of a Bell pair is a
    maximally mixed state, so a statevector simulator cannot hold the two
    halves separately.  Like entanglement-based QKD, we model each party's
    register by the *correlated Bell-measurement outcomes* of the shared
    pairs: both sides hold the same n_auth-bit string, encoded as the pure
    basis state |s>.  The joint |Phi+>^n is kept for reference/tests.  In a
    real deployment these registers are the physical entangled qubits;
    correlation checking and teleportation behave identically.
    """
    # joint EPR state
    qc = QuantumCircuit(2 * n_auth)
    for j in range(n_auth):
        qc.h(j)
        qc.cx(j, n_auth + j)
    joint = Statevector.from_instruction(qc)

    # Bell-basis "measurement outcomes" shared by TA and OBU (E91-style),
    # encoded in the Hadamard basis: a computational-basis interception then
    # disturbs the register (BB84-style disturbance), so measurement-based
    # cloning attempts are detectable.  Both parties hold the same encoding,
    # so honest correlation checks pass with fidelity 1.
    s = format(int.from_bytes(np.random.bytes(8), "big") & ((1 << n_auth) - 1),
               f"0{n_auth}b")
    from qiskit import QuantumCircuit as _QC
    h_layer = _QC(n_auth)
    for j in range(n_auth):
        h_layer.h(j)
    base = Statevector.from_label(s)
    obu_register = base.evolve(h_layer)
    verifier_ref = base.evolve(h_layer)
    return obu_register, verifier_ref, joint


# --------------------------------------------------------------------------
# Algorithm 2 - message signing by OBU
# --------------------------------------------------------------------------

def sign(kp: KeyPair, message: str, hardened: bool = True,
         obu_half: Statevector | None = None) -> SignaturePart:
    """Sign `message` with private key {a, b, c} (Algorithm 2).

    hardened=True attaches the OBU's pre-shared entangled half (teleported
    to the verifier) as the authentication register.
    """
    n = kp.n
    pub = kp.public
    _, bits = msg_to_bits(message, n)
    m_state = Statevector.from_label(bits)
    s_state = T(m_state, pub)               # |S_i> = T_i(|m_i>)

    auth: Statevector | None = None
    if hardened:
        if obu_half is None:
            raise ValueError("hardened signing requires the OBU's pre-shared "
                             "entangled half (setup, Algorithm 1)")
        # transmit the auth register by teleportation (paper Section 3.6);
        # ideal channel => receiver obtains the exact state
        from quantum.teleportation import teleport_register
        auth, _ = teleport_register(obu_half)

    return SignaturePart(pid=kp.pid, identity=kp.identity, data=s_state,
                         auth=auth, message=message)


# --------------------------------------------------------------------------
# Algorithm 3 - aggregation at RSU
# --------------------------------------------------------------------------

def aggregate(parts: list[SignaturePart]) -> AggregateSignature:
    """|S_agg> = tensor_i |S_i>  (Algorithm 3, Eq. 1)."""
    if not parts:
        raise ValueError("no signatures to aggregate")
    return AggregateSignature(parts=list(parts))


# --------------------------------------------------------------------------
# Algorithm 4 - verification at TA or CSP
# --------------------------------------------------------------------------

def verify_one(part: SignaturePart, message: str, pub: PublicKey,
               reference: Statevector | None = None,
               tolerance: float = 0.999) -> bool:
    """T_i^-1(|S_i>) ?= |m_i>  plus optional entanglement correlation check."""
    # literal check from Algorithm 4
    recovered = T_inverse(part.data, pub)
    _, bits = msg_to_bits(message, pub.n)
    expected = Statevector.from_label(bits)
    if fidelity(recovered, expected) < tolerance:
        return False

    # hardened check: received auth register must be the OBU's half of the
    # pre-shared entangled pair (same correlation string as the verifier's
    # stored reference); an adversary without the entangled half sends an
    # uncorrelated register and fails this check
    if reference is not None:
        if part.auth is None:
            return False
        return fidelity(part.auth, reference) >= tolerance
    return True


def verify(agg: AggregateSignature,
           messages: list[str],
           pubs: list[PublicKey],
           references: dict[str, Statevector] | None = None,
           tolerance: float = 0.999) -> dict:
    """Batch verification of |S_agg> (Algorithm 4).

    Args:
        agg: aggregate signature (tuple of factors).
        messages: the k original messages.
        pubs: the k public keys (retrieved by the verifier).
        references: pid -> stored reference half (hardened mode).

    Returns dict(valid=..., per_signer=[bool...]).
    """
    if not (len(messages) == len(pubs) == agg.size):
        raise ValueError("messages/public keys/signature parts mismatch")

    results: list[bool] = []
    for part, msg, pub in zip(agg.parts, messages, pubs):
        ref = None
        if references is not None:
            ref = references.get(part.pid)
            if ref is None:
                results.append(False)
                continue
        results.append(verify_one(part, msg, pub, ref, tolerance))

    return {"valid": all(results), "per_signer": results}
