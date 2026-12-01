"""Search for cost formulas: combine the standard operations of the paper's
cost model (constants from reference [34]) and find every combination that
evaluates to a target time. This is how each scheme's formula in Table 2 was
built - we now build our own.

Usage:
    python -m analysis.formula_search           # all targets
"""

from __future__ import annotations

# operation constants (ms), paper Section 6.4 / reference [34]
OPS = [
    ("t_h",   0.0083),   # elliptic-curve hash
    ("t_m",   0.0032),   # point multiplication
    ("t_a",   0.0012),   # point addition
    ("t_b",   0.0310),   # bilinear pairing
    ("t_q",   0.0020),   # quantum XOR (CNOT)
    ("t_u",   0.0010),   # unitary gate (Pauli X, Z, H)
    ("t_qh",  0.0150),   # quantum one-way hash
    ("t_cmp", 0.0200),   # quantum state comparison
]

# how many of each operation we allow (bounds keep the search finite)
BOUNDS = [3, 8, 20, 1, 12, 40, 3, 3]   # t_h, t_m, t_a, t_b, t_q, t_u, t_qh, t_cmp

TARGETS = {
    "sign (corrected)": 0.024,
    "verify":           0.026,
    "our hardened sign (base + teleport, n_a=8)": 0.088,
}


def find_formulas(target: float, max_terms: int = 10, limit: int = 25):
    """All coefficient combinations whose sum equals target exactly."""
    hits = []
    names = [n for n, _ in OPS]
    vals = [v for _, v in OPS]

    def rec(i: int, remaining: float, coeffs: list[int], total: int):
        if total > max_terms:
            return
        if i == len(OPS):
            if abs(remaining) < 1e-9:
                hits.append((total, list(coeffs)))
            return
        if remaining < -1e-9:
            return
        # prune: even using max of this op cannot reach target
        vmax = BOUNDS[i]
        if remaining - vmax * vals[i] > 1e-9 and i == len(OPS) - 1:
            return
        for c in range(vmax + 1):
            rec(i + 1, remaining - c * vals[i], coeffs + [c], total + c)

    rec(0, target, [], 0)
    hits.sort(key=lambda h: h[0])
    out = []
    for total, coeffs in hits[:limit]:
        terms = " + ".join(f"{c}{n}" for c, n in zip(coeffs, names) if c)
        out.append((terms if terms else "0", total))
    return out, len(hits)


def main() -> None:
    for label, target in TARGETS.items():
        found, count = find_formulas(target)
        print(f"\n=== target {target} ms  ({label}) ===")
        print(f"    {count} combinations found; simplest {len(found)}:")
        for terms, total in found:
            print(f"    {total:>3} ops : {terms}")

    # our own formulas: operation types our implementation really uses
    na = 8
    tu, tq, tqh, tcmp = 0.001, 0.002, 0.015, 0.020
    print("\n=== our project's own formulas (n_a = 8) ===")
    sign_lit = 9 * tu + tqh
    sign_hard = (9 + 4 * na) * tu + 2 * na * tq + tqh
    ver_lit = 6 * tu + tcmp
    ver_hard = 6 * tu + 2 * tcmp
    print(f"    Sign (literal)   = 9t_u + t_qh                  = {sign_lit:.4f} ms")
    print(f"    Sign (hardened)  = 41t_u + 16t_q + t_qh         = {sign_hard:.4f} ms")
    print(f"    Verify (literal) = 6t_u + t_cmp                 = {ver_lit:.4f} ms")
    print(f"    Verify (hardened)= 6t_u + 2t_cmp                = {ver_hard:.4f} ms")
    print(f"    Aggregate build  = 0 (structural, no gates)")
    print(f"    Aggregate validate (100) = 100 x {ver_lit:.4f} = {100 * ver_lit:.3f} ms")


if __name__ == "__main__":
    main()
