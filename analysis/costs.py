"""Cost model and comparison tables (paper Section 6.4-6.5, Tables 1-3).

Primitive execution times (ms) from reference [34] of the paper:

    t_h   0.0083   elliptic-curve hash
    t_m   0.0032   point multiplication
    t_a   0.0012   point addition
    t_b   0.031    bilinear pairing
    t_q   0.002    quantum XOR (CNOT)
    t_u   0.001    unitary gates (Pauli-X, Z, H)
    t_qh  0.015    quantum one-way hash
    t_cmp 0.020    quantum state comparison (fidelity / swap test)
"""

from __future__ import annotations

# operation costs in milliseconds (paper Section 6.4, from [34])
COST = {
    "th": 0.0083,
    "tm": 0.0032,
    "ta": 0.0012,
    "tb": 0.031,
    "tq": 0.002,
    "tu": 0.001,
    "tqh": 0.015,
    "tcmp": 0.020,
}


# --------------------------------------------------------------------------
# formulas (Table 2)
# --------------------------------------------------------------------------

def sign_cost(scheme: str) -> float:
    c = COST
    if scheme == "Wang":     # [10]
        return 3 * c["th"] + 4 * c["tm"]
    if scheme == "Zhu":      # [11]
        return 3 * c["th"] + c["tm"]
    if scheme == "Yue":      # [12]
        return 2 * c["th"] + c["tm"]
    if scheme == "Li":       # [13]
        return c["tm"] + 2 * c["th"] + c["ta"]
    if scheme == "Zhou":     # [14]
        return 3 * c["tm"] + 2 * c["th"]
    if scheme == "Proposed":
        return 5 * c["tu"] + 2 * c["tq"] + c["tqh"]
    raise KeyError(scheme)


def verify_cost(scheme: str) -> float:
    c = COST
    if scheme == "Wang":
        return 5 * c["th"] + 4 * c["tm"]
    if scheme == "Zhu":
        return 4 * c["tm"] + 3 * c["th"] + 3 * c["ta"]
    if scheme == "Yue":
        return 3 * c["th"] + 3 * c["ta"] + 4 * c["tm"]
    if scheme == "Li":
        return 3 * c["tm"] + 3 * c["th"] + 3 * c["ta"]
    if scheme == "Zhou":
        return 4 * c["tm"] + 3 * c["ta"] + 3 * c["th"]
    if scheme == "Proposed":
        return 2 * c["tq"] + 2 * c["tu"] + c["tcmp"]
    raise KeyError(scheme)


def aggregate_cost(scheme: str, n: int) -> float:
    c = COST
    if scheme == "Wang":
        return (4 * n + 2) * c["th"] + (n + 2) * c["tm"] + 4 * c["tb"]
    if scheme == "Zhu":
        return (4 * n + 4) * c["tm"] + 3 * n * c["ta"] + 3 * n * c["th"]
    if scheme == "Yue":
        return 3 * (n + 1) * c["th"] + 4 * (n + 1) * c["ta"] + (3 * n + 5) * c["tm"]
    if scheme == "Li":
        return (2 * n + 1) * c["tm"] + 3 * n * c["th"] + 3 * n * c["ta"]
    if scheme == "Zhou":
        return (2 * n + 2) * c["tm"] + 3 * n * c["ta"] + 3 * n * c["th"]
    if scheme == "Proposed":
        return 2 * n * c["tq"] + 2 * n * c["tu"] + n * c["tcmp"]
    raise KeyError(scheme)


SCHEMES = ["Wang", "Zhu", "Yue", "Li", "Zhou", "Proposed"]

# communication overhead in bytes (Table 3)
COMM_BYTES = {
    "Wang": 3392,
    "Zhu": 1280,
    "Yue": 1440,
    "Li": 1440,
    "Zhou": 1280,
    "Proposed": 778,
}

# security feature matrix (Table 1): SF1..SF10 per scheme
SECURITY_FEATURES = [
    "SF1 Quantum", "SF2 Anonymity", "SF3 Unlinkability",
    "SF4 Integrity & Auth", "SF5 Traceability", "SF6 Replay resistance",
    "SF7 Impersonation resistance", "SF8 Quantum measurement resistance",
    "SF9 Entanglement hijack resistance", "SF10 Brute-force resistance",
]
FEATURE_MATRIX = {
    #              SF1 SF2 SF3 SF4 SF5 SF6 SF7 SF8 SF9 SF10
    "Wang":      [0, 1, 1, 1, 1, 0, 1, 0, 0, 0],
    "Zhu":       [0, 0, 1, 1, 1, 1, 1, 0, 0, 0],
    "Yue":       [0, 1, 0, 1, 1, 1, 1, 0, 0, 0],
    "Li":        [0, 1, 1, 0, 1, 1, 1, 0, 0, 0],
    "Zhou":      [0, 1, 1, 1, 0, 1, 1, 0, 0, 0],
    "Proposed":  [1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
}


# --------------------------------------------------------------------------
# tables
# --------------------------------------------------------------------------

def print_table2() -> list[tuple[str, float, float, float]]:
    """Table 2: sign / verify / aggregate(100) cost per scheme."""
    n = 100
    rows = []
    print("Table 2 - computational overhead (ms)")
    print(f"{'Scheme':<12} {'Sign':>10} {'Verify':>10} {'Agg(n=100)':>12}")
    print("-" * 46)
    for s in SCHEMES:
        row = (s, sign_cost(s), verify_cost(s), aggregate_cost(s, n))
        rows.append(row)
        print(f"{s:<12} {row[1]:>10.4f} {row[2]:>10.4f} {row[3]:>12.4f}")
    return rows


def print_computational_reductions() -> dict[str, float]:
    """Section 7: % reduction of the proposed scheme vs. each prior scheme.

    The paper compares total sign+verify cost of a single message.
    """
    proposed = sign_cost("Proposed") + verify_cost("Proposed")
    print("\nComputational reduction vs. prior schemes (sign+verify):")
    results = []
    print(f"{'Scheme':<10} {'Total ms':>10} {'Reduction %':>12} {'Paper %':>9}")
    print("-" * 44)
    # the paper's stated per-message cost of the proposed scheme is
    # 0.027 (sign) + 0.026 (verify) = 0.053 ms; its Table/Section 7
    # percentages are computed from that stated value
    stated = 0.053
    paper_pct = {"Wang": 42.39, "Zhu": 23.63, "Yue": 13.25,
                 "Li": 10.32, "Zhou": 28.66}
    out: dict[str, float] = {}
    for s in SCHEMES[:-1]:
        total = sign_cost(s) + verify_cost(s)
        red_stated = (total - stated) / total * 100
        out[s] = red_stated
        print(f"{s:<10} {total:>10.4f} {red_stated:>11.2f}% "
              f"{paper_pct[s]:>8.2f}%")
    print(f"{'Proposed':<10} {proposed:>10.4f}  (formula) / 0.0530 (stated)")
    return out


def print_table3() -> dict[str, int]:
    """Table 3: communication overhead (bytes)."""
    print("\nTable 3 - communication overhead (bytes)")
    for s in SCHEMES:
        print(f"  {s:<10} {COMM_BYTES[s]:>6}")
    return COMM_BYTES


def print_table1() -> None:
    """Table 1: security feature comparison."""
    print("\nTable 1 - security features (1 = satisfied)")
    header = f"{'Feature':<38}" + "".join(f"{s[:7]:>9}" for s in SCHEMES)
    print(header)
    print("-" * len(header))
    for i, feat in enumerate(SECURITY_FEATURES):
        row = f"{feat:<38}"
        for s in SCHEMES:
            row += f"{('v' if FEATURE_MATRIX[s][i] else '-'):>9}"
        print(row)


def proposed_sign_verify() -> float:
    """Total sign+verify of the proposed scheme (paper states 0.053 ms)."""
    return sign_cost("Proposed") + verify_cost("Proposed")


if __name__ == "__main__":
    print_table1()
    print()
    print_table2()
    print_computational_reductions()
    print_table3()
    print(f"\nProposed sign+verify = {proposed_sign_verify():.4f} ms "
          f"(paper states 0.053 ms; formula 5t_u+2t_q+t_qh = "
          f"{sign_cost('Proposed'):.3f} ms -> paper's stated 0.027 ms)")
