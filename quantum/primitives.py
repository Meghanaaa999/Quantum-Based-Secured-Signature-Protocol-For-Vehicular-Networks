"""Core quantum primitives (paper Section 3.1-3.4, 3.8).

- Qubit preparation and Pauli encoding of private-key values
- Bell (entangled) states
- Measurement in the computational basis
- Quantum state comparison via swap test (operation cost t_cmp)
"""

from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

# Computational basis states |0>, |1>
KET0 = np.array([1, 0], dtype=complex)
KET1 = np.array([0, 1], dtype=complex)

# The four Bell states
BELL_STATES = {
    "phi+": np.array([1, 0, 0, 1], dtype=complex) / np.sqrt(2),
    "phi-": np.array([1, 0, 0, -1], dtype=complex) / np.sqrt(2),
    "psi+": np.array([0, 1, 1, 0], dtype=complex) / np.sqrt(2),
    "psi-": np.array([0, 1, -1, 0], dtype=complex) / np.sqrt(2),
}


def zero_state(n: int = 1) -> Statevector:
    """|0...0> on n qubits."""
    return Statevector.from_label("0" * n)


def pauli_string_state(bits: str) -> Statevector:
    """Encode a bit string as a computational-basis state |b1 b2 ... bn>."""
    return Statevector.from_label(bits)


def encode_private_key_state(a: int, b: int, c: int) -> Statevector:
    """|alpha_i> = sigma_x^a sigma_z^b sigma_x^c |0>  (paper Section 4.3).

    Applies Pauli-X^a, then Pauli-Z^b, then Pauli-X^c to |0>.
    With (a, b, c) in {0, 1}^3 this yields one of 8 single-qubit states.
    """
    qc = QuantumCircuit(1)
    if a % 2:
        qc.x(0)
    if b % 2:
        qc.z(0)
    if c % 2:
        qc.x(0)
    return Statevector.from_instruction(qc)


def bell_pair(kind: str = "phi+") -> Statevector:
    """Return one of the four Bell states as a Statevector."""
    if kind not in BELL_STATES:
        raise ValueError(f"unknown Bell state {kind!r}")
    return Statevector(BELL_STATES[kind].copy())


def make_bell_circuit(kind: str = "phi+") -> QuantumCircuit:
    """Circuit preparing a Bell state (entangled pair for distribution)."""
    qc = QuantumCircuit(2, name=f"bell_{kind}")
    qc.h(0)
    qc.cx(0, 1)
    if kind in ("phi-", "psi-"):
        qc.z(0)
    if kind in ("psi+", "psi-"):
        qc.x(1)
    return qc


def sample_bits(sv: Statevector, shots: int = 1) -> str:
    """Sample one computational-basis outcome from |psi>."""
    probs = sv.probabilities()
    idx = int(np.random.choice(len(probs), p=probs.real))
    return format(idx, f"0{sv.num_qubits}b")


def measure_all(sv: Statevector, shots: int = 1) -> str:
    """Measure every qubit in the computational basis (paper Section 3.8).

    Returns the most frequent outcome as a bit string (deterministic for
    computational-basis states; sampled otherwise).
    """
    counts: dict[str, int] = {}
    for _ in range(shots):
        b = sample_bits(sv)
        counts[b] = counts.get(b, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0]


def fidelity(sv1: Statevector, sv2: Statevector) -> float:
    """State fidelity |<psi|phi>|^2 (used for quantum state comparison, t_cmp)."""
    if sv1.num_qubits != sv2.num_qubits:
        raise ValueError("state dimensions differ")
    return float(abs(np.vdot(sv1.data, sv2.data)) ** 2)


def swap_test(sv1: Statevector, sv2: Statevector) -> float:
    """Probability of measuring 0 in the swap-test ancilla.

    Equals (1 + F)/2 for pure states; equal states give probability 1.
    Operation cost is t_cmp in the paper's cost model.
    """
    if sv1.num_qubits != sv2.num_qubits:
        raise ValueError("state dimensions differ")
    n = sv1.num_qubits
    # input: |psi>_A |phi>_B |0>_anc
    inp = np.kron(np.kron(sv1.data, sv2.data), [1, 0])
    # controlled-SWAP with ancilla (highest index) as control, then H test
    qc = QuantumCircuit(2 * n + 1)
    qc.h(2 * n)
    for i in range(n):
        qc.cswap(2 * n, i, n + i)
    qc.h(2 * n)
    out = Statevector(inp).evolve(qc)
    probs = out.probabilities()
    # qubit 0 is the LSB of the state index; ancilla is qubit 2n
    p0 = 0.0
    for idx, p in enumerate(probs):
        if ((idx >> (2 * n)) & 1) == 0:  # ancilla measured 0
            p0 += p
    return float(p0)


def apply_pauli_x(sv: Statevector, qubit: int = 0) -> Statevector:
    qc = QuantumCircuit(sv.num_qubits)
    qc.x(qubit)
    return sv.evolve(qc)


def apply_pauli_z(sv: Statevector, qubit: int = 0) -> Statevector:
    qc = QuantumCircuit(sv.num_qubits)
    qc.z(qubit)
    return sv.evolve(qc)
