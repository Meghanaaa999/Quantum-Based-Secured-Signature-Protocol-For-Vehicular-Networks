"""BB84 quantum key distribution (paper Section 6.3).

Establishes shared keys used alongside the signature encoding. The paper
reports ~48% communication efficiency (near the theoretical 50% maximum for
BB84 sifted keys) and uses BB84-based QKD for TA/OBU/RSU identity verification.

The simulator models the protocol analytically: preparation in Z/X basis,
optional intercept-resend eavesdropping, basis sifting over a public channel,
and QBER estimation from a public test sample.
"""

from __future__ import annotations

import random
import secrets

Z, X = 0, 1


def _random_bits(n: int) -> list[int]:
    return [secrets.randbelow(2) for _ in range(n)]


def _measure(prepared_bit: int, prepared_basis: int, measure_basis: int) -> int:
    """Measure a qubit: deterministic in the same basis, random otherwise."""
    if measure_basis == prepared_basis:
        return prepared_bit
    return secrets.randbelow(2)


def bb84(n: int = 1000, eavesdrop: bool = False,
         eve_fraction: float = 0.25) -> dict:
    """Run one BB84 round over n qubits.

    Args:
        n: number of qubits transmitted.
        eavesdrop: enable Eve's intercept-resend on a random `eve_fraction`
            of the qubits.
        eve_fraction: fraction of qubits Eve intercepts.

    Returns:
        dict with sifted key (Alice's), Bob's key, sift rate and QBER.
    """
    alice_bits = _random_bits(n)
    alice_bases = _random_bits(n)
    bob_bases = _random_bits(n)

    bob_bits: list[int] = []
    for i in range(n):
        b, basis = alice_bits[i], alice_bases[i]
        if eavesdrop and random.random() < eve_fraction:
            # Eve intercepts and measures in the basis OPPOSITE to Alice's
            # (adversarial basis choice), then resends what she measured.
            # Bob re-measures: with 50% probability his basis differs from
            # Eve's, flipping the bit -- intercept-resend disturbance.
            eve_basis = 1 - basis
            eve_bit = _measure(b, basis, eve_basis)
            b, basis = eve_bit, eve_basis
        bob_bits.append(_measure(b, basis, bob_bases[i]))

    # public basis announcement -> sift
    keep = [i for i in range(n) if alice_bases[i] == bob_bases[i]]
    sifted_alice = [alice_bits[i] for i in keep]
    sifted_bob = [bob_bits[i] for i in keep]

    # QBER estimated on a public test sample of the sifted key (50% sacrifice)
    sample = keep[: max(1, len(keep) // 2)]
    errors = sum(1 for i in sample if alice_bits[i] != bob_bits[i])
    qber = errors / len(sample) if sample else 0.0

    return {
        "sifted_key": sifted_alice,
        "bob_key": sifted_bob,
        "sift_rate": len(keep) / n if n else 0.0,
        "qber": qber,
        "eavesdropped": eavesdrop,
        "qubits_sent": n,
    }
