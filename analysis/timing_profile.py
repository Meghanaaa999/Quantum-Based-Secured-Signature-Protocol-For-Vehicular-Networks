"""Wall-clock profiling of Algorithms 1-4 (mentor questions: exact times).

Measures the REAL time each operation takes in our Qiskit statevector
implementation (classical CPU, Python 3.14 / Qiskit 2.5.2), which is
distinct from the paper's abstract cost model (Table 2, ms on quantum HW).

Usage:  python analysis.timing_profile
"""

from __future__ import annotations

import statistics
import time

from qiskit.quantum_info import Statevector

from crypto.keys import DEFAULT_KEY_BITS, keygen, quantum_one_way_f
from crypto.signature import (T, aggregate, make_entangled_halves, msg_to_bits,
                              sign, verify, verify_one)


def bench(fn, iters: int = 1000) -> float:
    """Median wall-clock time of fn() in microseconds."""
    ts = []
    for _ in range(iters):
        t0 = time.perf_counter()
        fn()
        ts.append((time.perf_counter() - t0) * 1e6)
    return statistics.median(ts)


def main() -> None:
    n = DEFAULT_KEY_BITS
    kp = keygen(n, "OBU-1")
    kp.pid = "PID-1"
    obu_half, ref, _joint = make_entangled_halves(8, "PID-1")
    msg = "speed=130;loc=zone-A;ts=1000"

    print(f"n = {n} qubits (statevector dim 2^{n} = {1 << n})")
    print(f"y = {kp.y:0{n}b}  popcount(y) = {bin(kp.y).count('1')}")
    print(f"w = {kp.w:0{n}b}  popcount(w) = {bin(kp.w).count('1')}")
    print()

    # ---- Algorithm 1 -------------------------------------------------
    print("ALGORITHM 1 (TA, one-time setup per OBU)")
    print(f"  keygen (a,b,c random)          {bench(lambda: keygen(16, 'x'), 2000):8.1f} us")
    print(f"  quantum_one_way_f  f(a,b,c)    {bench(lambda: quantum_one_way_f(kp), 2000):8.1f} us")
    print(f"  entangled halves (8 pairs)     {bench(lambda: make_entangled_halves(8, 'p'), 500):8.1f} us")
    print()

    # ---- Algorithm 2 -------------------------------------------------
    print("ALGORITHM 2 (OBU, per signature)")
    lit = bench(lambda: sign(kp, msg, hardened=False), 2000)
    print(f"  sign literal                   {lit:8.1f} us  (incl. f() via kp.public)")
    pub_cached = kp.public
    t0 = time.perf_counter()
    for _ in range(2000):
        _, bits = msg_to_bits(msg, n)
        T(Statevector.from_label(bits), pub_cached)
    nof = (time.perf_counter() - t0) * 1e6 / 2000
    print(f"  sign with precomputed pubkey   {nof:8.1f} us  (f() evaluated once at keygen)")
    hard = bench(lambda: sign(kp, msg, hardened=True, obu_half=obu_half), 500)
    print(f"  sign hardened                  {hard:8.1f} us  (incl. teleportation, 8 qubits)")
    print()

    # ---- Algorithm 3 -------------------------------------------------
    print("ALGORITHM 3 (RSU, per aggregate)")
    parts = [sign(kp, msg, hardened=False) for _ in range(100)]
    print(f"  aggregate (100 signatures)     {bench(lambda: aggregate(parts), 2000):8.1f} us"
          "   <- structural, no quantum gates")
    print()

    # ---- Algorithm 4 -------------------------------------------------
    print("ALGORITHM 4 (TA/CSP, per verification)")
    pub = kp.public
    print(f"  verify_one literal             {bench(lambda: verify_one(parts[0], msg, pub, None), 2000):8.1f} us")
    sig_h = sign(kp, msg, hardened=True, obu_half=obu_half)
    print(f"  verify_one hardened            {bench(lambda: verify_one(sig_h, msg, pub, ref), 500):8.1f} us")
    agg = aggregate(parts)
    msgs = [msg] * 100
    pubs = [pub] * 100
    t0 = time.perf_counter()
    for _ in range(10):
        verify(agg, msgs, pubs, None)
    print(f"  verify batch (n=100) literal   {(time.perf_counter() - t0) * 1e3 / 10:8.1f} ms per call")
    print()

    # ---- paper cost model (for contrast) -----------------------------
    from analysis.costs import COST, aggregate_cost, sign_cost, verify_cost
    print("PAPER COST MODEL (Table 2, abstract quantum hardware):")
    print(f"  Sign      = 5t_u+2t_q+t_qh  = {sign_cost('Proposed'):.3f} ms (paper states 0.027)")
    print(f"  Verify    = 2t_q+2t_u+t_cmp = {verify_cost('Proposed'):.3f} ms")
    print(f"  Aggregate(100)              = {aggregate_cost('Proposed', 100):.3f} ms")
    print(f"  constants: t_u={COST['tu']} t_q={COST['tq']} t_qh={COST['tqh']} "
          f"t_cmp={COST['tcmp']} ms")


if __name__ == "__main__":
    main()
