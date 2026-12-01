"""Print aggregate verification time (ms) for the signer-count table."""

from analysis.costs import SCHEMES, aggregate_cost

OMNET = [(10.5, 0.273), (46, 1.196), (193.5, 5.031)]
NS = [10.5, 46, 100, 193.5, 200]

header = "Scheme" + "".join(f"{str(n):>10}" for n in NS)
print(header)
print("-" * len(header))
for s in SCHEMES[:-1]:
    row = "".join(f"{aggregate_cost(s, n):>10.2f}" for n in NS)
    print(f"{s} et al.{row}")
row = "".join(f"{0.026 * n:>10.2f}" for n in NS)
print(f"Sunil et al. (paper, cost model){row}")
meas = dict(OMNET)
row = "".join(f"{meas[n]:>10.2f}" if n in meas else f"{'-':>10}" for n in NS)
print(f"Proposed (ours, OMNeT++ runs){row}")
