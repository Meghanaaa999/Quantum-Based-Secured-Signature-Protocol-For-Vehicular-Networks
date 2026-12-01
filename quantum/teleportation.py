"""Quantum teleportation (paper Section 3.6).

Transfers an arbitrary quantum state |psi> from sender to receiver using a
pre-shared Bell pair plus two classical bits -- the state itself is never
transmitted. The scheme uses teleportation to move encoded signature states
|S_i> from OBUs to RSUs and to distribute entanglement during setup
(Algorithm 1).

Implementation note: branches are computed with exact statevectors (no Aer
backend), so tests can assert perfect fidelity for every measurement outcome.
"""

from __future__ import annotations

import numpy as np
from qiskit import QuantumCircuit
from qiskit.quantum_info import Statevector

_UP = np.array([1, 0], dtype=complex)
_DOWN = np.array([0, 1], dtype=complex)


def _pre_correction_circuit() -> QuantumCircuit:
    """q0 = message (initialized externally), q1 = sender, q2 = receiver.

    Steps: pre-share |Phi+> between q1,q2, then Bell measurement basis
    change on q0,q1. Measurements are left symbolic; branches are extracted
    by projection afterwards.
    """
    qc = QuantumCircuit(3)
    qc.h(1)          # entanglement distribution
    qc.cx(1, 2)
    qc.cx(0, 1)      # joint Bell measurement basis change
    qc.h(0)
    return qc


def teleport_branches(psi: Statevector) -> dict[tuple[int, int], Statevector]:
    """Run teleportation for `psi` (1 qubit).

    Returns {(c0, c1): receiver_state_after_corrections} for all four Bell
    measurement outcomes, where c0 is the measurement of q0 and c1 of q1.
    Every branch must equal `psi` exactly (perfect fidelity).
    """
    if psi.num_qubits != 1:
        raise ValueError("teleportation takes a single-qubit state")

    qc = QuantumCircuit(3)
    # initialize message qubit without touching the entangled pair
    qc.initialize(Statevector(np.r_[psi.data, np.zeros(6, dtype=complex)]))
    qc = qc.compose(_pre_correction_circuit(), [0, 1, 2])
    out = Statevector.from_instruction(qc).data

    branches: dict[tuple[int, int], Statevector] = {}
    for c0 in (0, 1):
        for c1 in (0, 1):
            # index bits (LSB first) = q0,q1,q2
            amps = np.array([out[c0 + 2 * c1 + 4 * r] for r in (0, 1)])
            norm = np.linalg.norm(amps)
            if norm < 1e-12:
                continue  # outcome has zero probability
            amps = amps / norm
            # receiver applies X^c1 then Z^c0  (paper's correction step)
            if c1:
                amps = amps[::-1]
            if c0:
                amps = amps * np.array([1, -1])
            branches[(c0, c1)] = Statevector(amps)
    return branches


def teleport(psi: Statevector) -> tuple[Statevector, float]:
    """Teleport `psi` and return (reconstructed_state, fidelity).

    Uses the most likely Bell outcome branch (all outcomes reconstruct `psi`
    perfectly in the ideal protocol, so fidelity is 1 regardless of branch).
    """
    branches = teleport_branches(psi)
    if not branches:
        raise RuntimeError("no outcome branches")
    (c0, c1), state = next(iter(branches.items()))
    fid = float(abs(np.vdot(psi.data, state.data)) ** 2)
    return state, fid


def decompose_product(sv: Statevector) -> list[Statevector]:
    """Split a separable n-qubit register into its single-qubit factors.

    Raises ValueError if any single-qubit reduction is mixed (i.e. the
    register is entangled across qubits and cannot be teleported qubit-wise).
    """
    from qiskit.quantum_info import partial_trace

    n = sv.num_qubits
    factors: list[Statevector] = []
    for q in range(n):
        rho = partial_trace(sv, [i for i in range(n) if i != q])
        m = rho.data
        if not np.allclose(m @ m, m, atol=1e-9):
            raise ValueError("register is entangled across qubits; "
                             "cannot be decomposed into single-qubit factors")
        vals, vecs = np.linalg.eigh(m)
        vec = vecs[:, int(np.argmax(vals))]
        idx = int(np.argmax(np.abs(vec)))
        vec = vec * np.exp(-1j * np.angle(vec[idx]))  # fix global phase
        factors.append(Statevector(vec))
    return factors


def teleport_register(sv: Statevector) -> tuple[Statevector, float]:
    """Teleport an n-qubit separable register (qubit-wise, shared EPR pairs).

    Returns (reconstructed_register, min_fidelity_over_qubits).
    """
    if sv.num_qubits == 1:
        return teleport(sv)
    factors = decompose_product(sv)
    out: list[np.ndarray] = []
    fids: list[float] = []
    for f in factors:
        state, fid = teleport(f)
        out.append(state.data)
        fids.append(fid)
    # recombine with qubit 0 as the least-significant factor (Qiskit order):
    # np.kron(a, b) puts a in the high bits, so prepend each new factor
    data = out[0]
    for part in out[1:]:
        data = np.kron(part, data)
    return Statevector(data), min(fids)
