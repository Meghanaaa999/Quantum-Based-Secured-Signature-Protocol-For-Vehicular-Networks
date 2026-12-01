"""Micro-breakdown: where each signature's time goes (n = 16)."""

import statistics
import time

from qiskit.quantum_info import Statevector

from crypto.keys import keygen, quantum_one_way_f
from crypto.signature import T, T_inverse, apply_E, apply_F, msg_to_bits
from quantum.primitives import fidelity, swap_test


def med(fn, iters=500):
    ts = []
    for _ in range(iters):
        t0 = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t0) * 1e6)
    return statistics.median(ts)


def main():
    kp = keygen(16, "OBU-1")
    pub = kp.public
    msg = "speed=130;loc=zone-A;ts=1000"
    _, bits = msg_to_bits(msg, 16)
    m = Statevector.from_label(bits)

    print("SIGN breakdown (n=16):")
    print("  msg_to_bits (SHA-256 encode)   %8.1f us" % med(lambda: msg_to_bits(msg, 16)))
    print("  Statevector.from_label |m>     %8.1f us" % med(lambda: Statevector.from_label(bits)))
    print("  apply_E (%d X gates)      " % bin(pub.y).count("1")
          + "%8.1f us" % med(lambda: apply_E(m, pub.y)))
    sT = T(m, pub)
    print("  T = F.E (full sign op)         %8.1f us" % med(lambda: T(m, pub)))
    print("  quantum_one_way_f f(a,b,c)     %8.1f us" % med(lambda: quantum_one_way_f(kp)))

    print("VERIFY breakdown (n=16):")
    print("  T_inverse (%d Z + %d X)   "
          % (bin(pub.w).count("1"), bin(pub.y).count("1"))
          + "%8.1f us" % med(lambda: T_inverse(sT, pub)))
    print("  fidelity compare (state cmp)   %8.1f us" % med(lambda: fidelity(m, m)))
    # swap test builds a (2n+1)-qubit register -> only feasible for the
    # n_auth = 8-qubit authentication registers (17 qubits), not for n=16
    # signatures (33 qubits = 64 GiB).  verify() therefore uses fidelity().
    a = Statevector.from_label("01010101")
    b = Statevector.from_label("10101010")
    print("  swap_test on 8-qubit auth reg   %8.1f us"
          % med(lambda: swap_test(a, b), 30))


if __name__ == "__main__":
    main()
