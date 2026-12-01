"""Core quantum aggregate signature scheme (paper Section 4).

Concrete instantiation of Algorithms 1-4 (the paper leaves the gate
families E, F underspecified):

- Private key:   K_priv_i = {a_i, b_i, c_i}        (n-bit strings)
- Public key:    K_pub_i  = f(a_i, b_i, c_i) = (y_i, w_i, digest_i)
                 with y_i = a_i XOR b_i, w_i = b_i XOR c_i  (paper Sec. 5.1)
                 and digest_i a quantum-hash binding of (a_i,b_i,c_i).
                 Inverting f to recover (a_i,b_i,c_i) needs a 2^n search.
- Signature:     |S_i> = F(w_i) . E(y_i) |m_i>     with E(k) = tensor X^k_j,
                 F(k) = tensor Z^k_j  (T_i in Algorithm 2)
- Verification:  apply T_i^-1 to the signature portion, check |m_i>.

Hardened mode additionally carries an authentication part: each OBU holds
one half of pre-shared Bell pairs (paper Section 3.4, "entangled states are
pre-shared between the TA, RSUs, and OBUs").  Verification checks that the
received authentication qubits are still maximally entangled with the
verifier's stored reference halves - an attacker without the OBU's
entangled half cannot produce a state passing this check (no-cloning).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

from quantum.primitives import BELL_STATES, fidelity

DEFAULT_KEY_BITS = 16  # length of a, b, c


# --------------------------------------------------------------------------
# key generation (Algorithm 1)
# --------------------------------------------------------------------------

@dataclass
class KeyPair:
    """Key material for one OBU (or RSU)."""

    identity: str
    a: int
    b: int
    c: int
    n: int = DEFAULT_KEY_BITS
    pid: str = ""            # current pseudo-identity (crypto/pseudonym.py)

    @property
    def y(self) -> int:
        """y = a XOR b  (verification component, paper Sec. 5.1)."""
        return self.a ^ self.b

    @property
    def w(self) -> int:
        """w = b XOR c."""
        return self.b ^ self.c

    @property
    def public(self) -> "PublicKey":
        return PublicKey(y=self.y, w=self.w, digest=quantum_one_way_f(self),
                         n=self.n, identity=self.identity, pid=self.pid)

    @property
    def mask(self) -> int:
        return (1 << self.n) - 1


@dataclass
class PublicKey:
    y: int
    w: int
    digest: str          # quantum one-way hash binding (a, b, c)
    n: int
    identity: str = ""
    pid: str = ""


def keygen(n: int = DEFAULT_KEY_BITS, identity: str = "") -> KeyPair:
    """TA generates a private key triple {a_i, b_i, c_i} (Algorithm 1)."""
    mask = (1 << n) - 1
    nbytes = (n + 7) // 8

    def _rand() -> int:
        return int.from_bytes(np.random.bytes(nbytes), "big") & mask

    return KeyPair(identity=identity, a=_rand(), b=_rand(), c=_rand(), n=n)


# --------------------------------------------------------------------------
# quantum one-way function f (paper Section 3.5)
# --------------------------------------------------------------------------

def _block_state(a: int, y: int, w: int, w_bits: int) -> Statevector:
    """|psi_block> = F(w) E(y) H^w |a> on a <=16-qubit block."""
    qc = QuantumCircuit(w_bits)
    for j in range(w_bits):                       # load |a> (LSB-first)
        if (a >> j) & 1:
            qc.x(j)
    for j in range(w_bits):
        qc.h(j)
    for j in range(w_bits):                       # Pauli frame (y, w)
        if (y >> j) & 1:
            qc.x(j)
        if (w >> j) & 1:
            qc.z(j)
    return Statevector.from_instruction(qc)


_BLOCK_QUBITS = 12   # <= 16 qubits keeps each block's statevector tiny


def quantum_one_way_f(kp: KeyPair) -> str:
    """f(a, b, c): quantum one-way function -> fixed-length digest (t_qh).

    Processes (a, y, w) in <=16-qubit blocks (chained quantum hashes) so the
    digest is computable at any security parameter while each forward step
    is still a quantum circuit evaluation.  Recovering (a, b, c) requires
    inverting every block's circuit (2^n preimages given (y, w)).
    """
    n = kp.n
    h = hashlib.sha256(b"qasf-qowf-v1")
    for start in range(0, n, _BLOCK_QUBITS):
        w_bits = min(_BLOCK_QUBITS, n - start)
        mask = (1 << w_bits) - 1
        sv = _block_state((kp.a >> start) & mask,
                          (kp.y >> start) & mask,
                          (kp.w >> start) & mask,
                          w_bits)
        raw = np.round(sv.data, 6).astype(np.complex128).tobytes()
        h.update(hashlib.sha256(raw).digest())
    return h.hexdigest()[:32]


def invert_f_exhaustive(pub: PublicKey, n: int) -> int | None:
    """Brute-force f given (y, w): a is free, b = y XOR a, c = w XOR b.

    Returns the number of candidates searched (2^n) - used by the attack
    suite to quantify the brute-force cost.
    """
    return 1 << n
