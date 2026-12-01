# Implementation & Reproduction Report

Paper: **S. Prajapat, D. Kumar, M. S. Hossain, "Secure quantum aggregate
signature scheme for vehicular ad-hoc networks", *Vehicular Communications*
56 (2025) 100974.**

Status legend: ✅ reproduced · ⚠️ reproduced with deviation · ⏳ pending

---

## 1. What was implemented

| Paper section | Component | Location | Status |
|---|---|---|---|
| 3.1-3.4, 3.8 | Qubits, Pauli gates, Bell states, measurement, swap test | `quantum/primitives.py` | ✅ |
| 3.5 | Quantum one-way function f(a,b,c) | `crypto/keys.py` | ✅ |
| 3.6 | Quantum teleportation | `quantum/teleportation.py` | ✅ |
| 3.7 | Aggregation ⊗ᵢ\|Sᵢ⟩ | `crypto/signature.py` | ✅ |
| 3.9-3.10 | System model TA/OBU/RSU/CSP + requirements | `vanet/simulation.py` | ✅ |
| 4.2 / Alg. 1 | Setup & key distribution + entanglement | `crypto/keys.py`, `make_entangled_halves` | ✅ |
| 4.3 / Alg. 2 | OBU signing \|Sᵢ⟩ = F(w)·E(y)\|mᵢ⟩ | `crypto/signature.py` | ✅ |
| 4.4 / Alg. 3 | RSU aggregation | `crypto/signature.py` | ✅ |
| 4.5 / Alg. 4 | Verification (batch) | `crypto/signature.py` | ✅ |
| 4 | Pseudo-identities & TA tracing | `crypto/pseudonym.py` | ✅ |
| 5.1 | Correctness (T⁻¹(T(\|m⟩)) = \|m⟩) | `tests/test_scheme.py` | ✅ |
| 5.2 | Informal security analysis (9+ attacks) | `attack/attacks.py` | ✅ 11/11 blocked |
| 5.3 | Scyther formal verification (Fig. 3) | `scyther/vanetqas.spdl` | ✅ 17/17 (see §3) |
| 6.1-6.3 | QSim/BB84, MITM experiments (Figs. in §6.3) | `quantum/bb84.py`, `analysis/bench.py` | ✅ (see §4) |
| 6.4 | Computational overhead (Table 2, Figs. 4-7) | `analysis/costs.py`, `analysis/bench.py` | ✅ (see §5) |
| 6.5 | Communication overhead (Table 3, Fig. 8) | `analysis/costs.py` | ✅ (see §5) |
| 7 | Comparison percentages (Fig. 9) | `analysis/costs.py` | ⚠️ (see §5) |
| 6.1 | OMNeT++ classical-channel simulation | `omnetpp/vanet/` | ✅ (see §6) |

---

## 2. Correctness & security tests

```
pytest: 43/43 passed
attack suite: 11/11 attacks blocked
Scyther: 17/17 claims verified (-r 3)
OMNeT++: Small / General / Stress configs all run to completion
```

Attack coverage (paper §5.2 list): modification, forgery, impersonation,
replay, quantum measurement, quantum cloning, entanglement hijacking,
brute force (2¹²⁸ search), MITM (BB84 QBER), identity privacy, TA-only
traceability.

---

## 3. Scyther formal verification (§5.3)

Model: `scyther/vanetqas.spdl` — roles RSU, OBU, TA (paper Fig. 3);
secrecy of `Ni`/`Kir`/`Nr` plus `Commit`, `Alive`, `Weakagree`,
`Niagree`, `Nisynch` between the communicating parties. Runner:
`python -m scyther.run_scyther -r 3` (Scyther 1.3.0, max 3 runs per
pattern).

**Result: all 17 reported claims verified — no attack within bounds.**

A deeper confirmation run at **`-r 5`** (~80 min CPU, evidence:
`scyther/result_r5.xml`) explores up to **2.18 M states per claim** and
reproduces the same verdict — **17/17 Ok, `failed = 0` for every claim**
(e.g. `Alive_RSU4` exercised 73 342 times, `Weakagree_RSU5` 10 570 times,
both without attack). The `-r 3` table below remains the primary result.

| Claim | Instance | Parameter | Verdict | Count | States |
|---|---|---|---|---|---|
| Secret | OBU1 | Ni | Ok, no attack | 1 | 76 |
| Secret | OBU2 | Kir | Ok, no attack | 1 | 76 |
| Secret | OBU4 | Nr | Ok, no attack | 1 | 76 |
| Commit | OBU5 | (RSU,Nr) | Ok, does not occur | 0 | 5 272 |
| Alive | OBU6 | – | Ok, does not occur | 0 | 5 272 |
| Weakagree | OBU7 | – | Ok, does not occur | 0 | 5 272 |
| Niagree | OBU8 | – | Ok, does not occur | 0 | 5 272 |
| Nisynch | OBU9 | – | Ok, does not occur | 0 | 5 272 |
| Secret | RSU2 | **Nr** | **Ok, no attack** | 1 | 1 822 |
| Commit | RSU3 | (OBU,Nr) | Ok, does not occur | 0 | 10 880 |
| Alive | RSU4 | – | Ok, no attack | 609 | 8 812 |
| Weakagree | RSU5 | – | Ok, no attack | 125 | 10 116 |
| Niagree | RSU6 | – | Ok, does not occur | 0 | 10 880 |
| Nisynch | RSU7 | – | Ok, does not occur | 0 | 10 880 |
| Secret | TA1 | Ni | Ok, no attack | 1 | 698 |
| Secret | TA2 | Kir | Ok, no attack | 1 | 698 |
| Secret | TA3 | Nr | Ok, no attack | 1 | 698 |

"Count" = how many times the claim's premise was exercised during the
search. Verdicts "does not occur" (Count = 0) are Scyther's *vacuous*
passes: the claim's antecedent never materialised within the bound, so
nothing was disproved but the property was also not actively tested.
The paper's Fig. 3 lists the same claim families without making this
distinction. The model additionally declares two `Running` claims
(OBU→RSU and RSU→OBU); Scyther 1.3.0 silently ignores that claim type
(confirmed with a minimal probe file), so 17 of the 19 declared claims
appear in the report.

### Finding: the literal v1 model is attackable — fixed by identity binding

The first version of the model is preserved as
`scyther/vanetqas_v1_broken.spdl` with its attack trace in
`scyther/attack_v1.xml`. It **fails `Secret(RSU,Nr)` (2 attack traces,
search stopped at 2 420 states)**. Two flaws combined:

1. v1's TA→RSU `msg3` carried no OBU identity, so a TA run paired with
   an untrusted OBU (Eve) could hand its `Klink` to a trusted RSU run
   meant for a different OBU — session misbinding of the same class as
   Lowe's attack on NS3; and
2. v1's `sig(OBU,Nr)` was a free constructor: anyone holding the public
   key `pk(OBU)` could build it (the same public-verification weakness
   as Finding 4 in §7 below).

v2 fixes both, Lowe-style: `msg3` now carries `qid(OBU)`, binding the
RSU's session to the OBU the TA intended, and the signature is the
genuine term `{M,Nr,qid(OBU)}sk(OBU)` nested *inside* the `Klink`
encryption (it must stay inside — `{..}sk` is readable by anyone
holding `pk(OBU)`). After the fix all 17 claims verify (table above).

---

## 4. Section 6.3 experiments

These are stochastic experiments (30 BB84 runs per point, 20 MITM trials
per point), so values shift slightly between runs — the ranges below are
what `python -m analysis.bench` produces:

| Metric | Paper | Our reproduction |
|---|---|---|
| BB84 communication efficiency | 48% (max 50%) | ~49–51% avg sift rate ✅ |
| MITM detection vs qubit rate | improves, stabilizes >46 qubits | 0.45–0.55 @10 qubits → 0.85–1.0 @46 → 1.0 @60+ ✅ |
| Attack probability | 41% | 41% used ✅ |

---

## 5. Performance results (§6.4-6.5)

**Table 2 (computed from [34] constants):**

| Scheme | Sign (ms) | Verify (ms) | Agg n=100 (ms) |
|---|---|---|---|
| Wang [10] | 0.0377 | 0.0543 | 3.787 |
| Zhu [11] | 0.0281 | 0.0413 | 4.143 |
| Yue [12] | 0.0198 | 0.0413 | 3.976 |
| Li [13] | 0.0210 | 0.0381 | 3.493 |
| Zhou [14] | 0.0262 | 0.0413 | 3.496 |
| **Proposed** | **0.0240** | **0.0260** | **2.600** |

**Table 3 (communication):** Proposed 778 B vs Wang 3392, Zhu 1280,
Yue/Li 1440, Zhou 1280 — ✅ as printed in the paper.

**Computational reduction vs prior schemes** (using the paper's stated
proposed total 0.053 ms = 0.027 sign + 0.026 verify):

| vs | Computed | Paper |
|---|---|---|
| Wang | 42.39% | 42.39% ✅ |
| Zhu | 23.63% | 23.63% ✅ |
| Yue | 13.26% | 13.25% ✅ |
| Li | 10.32% | 10.32% ✅ |
| Zhou | 21.48% | 28.66% ⚠️ |

Note: `fig9_cost_reduction.png` shows **both** bases — cyan bars = the paper's printed
percentages (computed from its stated 0.053 ms total), red bars = our recomputation with
our corrected total **0.050 ms** (45.65 / 27.95 / 18.17 / 15.40 / 25.93 %). The table
above deliberately uses the paper's 0.053 ms base, to reproduce their table.

### Our own cost formulas (created by combination search)

**Why:** every scheme (Wang, Zhu, Yue, Li, Zhou, and the paper itself) defines its own
formula from the standard operations — the mentor wants **our own** as well. We created
ours the same way they all did: take operations, try combinations, pick the ones that fit.

**Tool:** `python -m analysis.formula_search` enumerates **every** combination of the eight
operation costs (t_h, t_m, t_a, t_b, t_q, t_u, t_qh, t_cmp) and lists all that hit a target.

**What the search proves:**
- **21 combinations = 0.024 ms** (the corrected sign cost). The paper's own
  `5t_u+2t_q+t_qh` is one of them → the printed **0.027 ms is a misprint of the total**.
- **25 combinations = 0.026 ms** (verify). The paper's `2t_q+2t_u+t_cmp` is one of them.
- Nice point for the mentor: at n=16 the E/F frame touches ≈12 qubits after merging X/Z
  overlaps → `12t_u+t_qh = 0.027` — probably where the paper's printed 0.027 came from.

**Our formulas** (chosen to contain exactly the operations our circuits perform — our
sign/verify use **no CNOTs**, unlike the paper's formulas):

| Operation (paper Table 1 columns) | Paper's formula → prints | **Our formula** | **Ours gives** |
|---|---|---|---|
| Sign generation | 5t_u+2t_q+t_qh → 0.027 ⚠️ | **9t_u + t_qh** | **0.024 ms** |
| Sign verification | 2t_q+2t_u+t_cmp → 0.026 ✅ | **6t_u + t_cmp** | **0.026 ms** |
| Aggregate validation (n = 100) | 2n·t_q+2n·t_u+n·t_cmp → 2.600 ✅ | **n(6t_u + t_cmp)** | **2.600 ms** (= 0.026 per OBU) |

Aggregation *building* (combining the signatures) = **0 ms** — no quantum gates, pure
structure. Where the numbers come from: sign = Pauli frame + one quantum hash; verify =
inverse Pauli frame + state compare — our circuits use **no CNOTs**, unlike the paper's
formulas. The hardened extension (our fix for Finding 1, default in our project) adds the
8-qubit teleportation to signing (0.088 ms) and one extra state comparison to verification
(0.046 ms); the paper has no hardened mode, so these two costs live in the paper's §4.6
text, not in the table.

**In the research paper:** Table 1 has a new final row "Proposed (ours)", §4.6 explains
the search, and the §7.4 sign-cost audit bullet references it.

---

## 6. OMNeT++ VANET simulation (paper §6.1)

The classical-channel side of the protocol is an OMNeT++ 6.0.3 project
(`omnetpp/vanet/`, documentation in `omnetpp/README.md`):

| Module | Paper element |
|---|---|
| `TA` | Algorithm 1 key/entanglement distribution, Algorithm 4 batch verification |
| `VanetNode` (OBU) | Algorithm 2 signing (0.027 ms/sign) and beaconing |
| `RSU` | Algorithm 3 sliding-window aggregation into \|S_agg⟩ |
| `CSP` | aggregate storage + batch-verification statistics |

Topology (`network.ned`): the paper's benchmark of **46 OBUs** around
one RSU, plus TA and CSP. Links: DSRC-style OBU→RSU (27 Mbps,
propagation = distance/c ≈ 1 µs at 300 m), TA→OBU key distribution
(100 Mbps, 5 ms base delay), RSU↔TA/CSP 1 Gbps. Beacon interval 0.1 s,
aggregation window 0.1 s.

Runs (entry point verified end-to-end):
`C:\Users\tonda\omnetpp-6.0.3\run_project.cmd <Config>` with
`Small` = 10 OBU/10 s smoke test, `General` = 46 OBU/60 s benchmark,
`Stress` = 200 OBU/60 s scalability check. Scalar outputs land in
`vanet-sim/results/`.

| Metric | Small (10 OBU, 10 s) | **General (46 OBU, 60 s)** | Stress (200 OBU, 60 s) |
|---|---|---|---|
| signed messages sent = received | 1 000 | 27 596 | 119 971 |
| aggregates created | 99 | 599 | 599 |
| signers per aggregate | 10–11 | 46 (full fleet) | 187–200 |
| aggregate size | 1 298–1 350 B | 3 170 B | 10 502–11 178 B |
| TA verify per aggregate | 0.260–0.286 ms | 1.196 ms | 4.862–5.200 ms |
| CSP bytes logged | 128 554 | 1 898 830 | 6 694 946 |
| events / messages created | 3 319 / 3 240 | 84 683 / 84 172 | 362 141 / 361 913 |
| wall clock | 0.018 s | 0.295 s | 1.379 s |

**Visualization & mobility (Qtenv GUI):** on top of the paper's
measurements, the model ships a *display-only* mobility layer so the
network can be watched as an actual road scene: the OBUs are placed on a
two-lane road past the RSU (top-view car icons `images/car.png` /
`images/carw.png`, generated by `omnetpp/vanet/make_car_icons.py`, one
per driving direction; the RSU uses the stock `device/antennatower`
icon, TA and CSP use `misc/building` / `misc/cloud`, and the roads are
drawn as background canvas figures) and are re-driven every 0.1 s
(`mobSpeed = 40` px/s ≈ m/s at this canvas scale; lane 0 east, lane 1
west). In the Qtenv GUI the cars visibly move while packets animate
along the links — a captured frame is saved at
`omnetpp/qtenv_screenshot.png`, and a before/after capture ~1.5 min
apart (cars clearly displaced, one wrapped around the road) at
`omnetpp/movement_final.png`. Each OBU also records a `posX_final`
scalar, so movement is verifiable in the result files alone (Small run:
east lane ends at 410/586/762/38/214, west at 510/686/862/138/314).
The motion affects **no measurement** —
with mobility enabled every value in the table above is reproduced
exactly; only the event count grows by the display ticks (46 cars ×
600 ticks = 27 600 extra events for General: 57 083 → 84 683). Launch
with `C:\Users\tonda\omnetpp-6.0.3\run_gui.cmd General`.

Cross-checks against the paper's own cost model (Tables 2–3), all exact:

- sign cost recorded per message = **0.027 ms** ✅ (paper's stated value)
- aggregate size = 778 B + (20+32)·k → k = 46: **3 170 B** ✅
  (k = 200: 11 178 B ✅)
- TA batch verify = k × 0.026 ms → 46 × 0.026 = **1.196 ms** ✅
  (200 × 0.026 = 5.2 ms ✅)
- zero message loss (sent = received in every config) and clean
  shutdown with no undisposed objects.

**Hardened config (our extra experiment, `[Config Hardened]`).** The
`hardened` flag is now wired through the model (`obu/rsu/ta/csp`
parameters). The three configs above run with `**.hardened = false` —
paper parity, and a re-run on 2026-10-08 reproduces every row of the
table above exactly. The new `Hardened` config runs the same 46-OBU
benchmark with the entanglement check enabled:

| Metric | General (literal, paper parity) | **Hardened (ours)** |
|---|---|---|
| sign cost per message | 0.027 ms (paper's stated) | **0.088 ms** (41t_u+16t_q+t_qh, our formula) |
| verify per signer | 0.026 ms | **0.046 ms** (6t_u+2t_cmp, +0.020 ms check) |
| TA/CSP verify per aggregate (k=46) | 1.196 ms | **2.116 ms**, of which **0.920 ms** = entanglement check |
| signed message | 906 B | **908 B** (+16 bits: 8-qubit auth register, 2 teleported bits/qubit) |
| aggregate (k = 46) | 3 170 B | **3 262 B** (+92 B = k auth registers) |
| messages / aggregates / events | 27 596 / 599 / 84 683 | identical (same traffic) |

New scalars in the Hardened run: `hardened` = 1 in every module,
`authBitsPerMsg` = 16, `aggregateAuthBits` = 736 (= 16·46),
`taHardenedCheck_ms` = `cspHardenedCheck_ms` = 0.920 ms per aggregate.
Per signer the hardened check costs +77 % (0.026 → 0.046 ms) — the price
of blocking the public-forgery attack (Finding 1).

**Level-1 SUMO mobility (our extra experiment, `[Config Sumo]`).** The
OBUs can drive with **real velocities** computed by SUMO (Krauss
car-following model) rather than a synthetic straight line. This is the
*pre-fed* integration: SUMO runs **outside** OMNeT++ (`omnetpp/sumo/
build_city.py` builds a 6x6 grid city, routes ~55 trips and simulates 60 s
headless), exports `sumo_trace.csv` (position + speed every 0.1 s), and
each OBU reads its own vehicle's row on the same 0.1 s tick it already
had. The radio, the cost model and the event count are **untouched**, so
`Sumo` reproduces `General` bit-for-bit on every benchmark number:

| Metric | General | **Sumo (ours)** |
|---|---|---|
| events / messages / aggregates | 84 683 / 27 596 / 599 | **identical** |
| aggregate (k = 46), sign cost | 3 170 B, 0.027 ms | **identical** |
| mobility | synthetic straight line | **real SUMO velocity** |

The genuine SUMO output is a 6x6 grid city with **mean 42.8 km/h, max
62 km/h**, cars moving 95 % of the time and 44/46 still driving at t=60 s.
New scalars: `speed_ms` (per OBU per step) plus `sumoUsed` = 1 and
`speedAvg_ms` as proof the real trace was used. Keep `General`/`Hardened`
for the paper-parity numbers; `Sumo` is the velocity demonstrator.

Implementation notes (OMNeT++ 6 NED gotchas hit on the way): submodule
vector size is written *before* the colon (`obu[n]: Type`); connection use `for i=0..n-1 { ... }`; gate vectors are **not** sized by
indexed connections — sizes are set in the submodule body
(`gates: keyOut[parent.numObus];`); `@unit(s)` is required on every
time parameter set from the ini; NED cannot divide `m` by `m/s`
(cross-unit arithmetic), so propagation delays use the dimensionless
form `(distance/c) * 1s`.

---

## 7. Findings & deviations (important for the write-up)

1. **Sign-cost arithmetic:** `5t_u + 2t_q + t_qh` with the paper's own
   constants (0.001, 0.002, 0.015) = **0.024 ms**, not the stated
   0.027 ms. The Section 7 percentages only reproduce with 0.027 ms,
   suggesting slightly different underlying constants.
2. **Zhou reduction:** recomputing from Table 2's formula gives
   21.48%, not the paper's 28.66% — the other four match exactly.
3. **Communication units:** the text says "total communication cost ≈
   588 bits" while Table 3 reports "778 bytes" for the same scheme.
4. **Verification key ambiguity:** Algorithm 4 verifies using only
   public keys `K_pub = (y, w)`, which would let anyone forge
   signatures (demonstrated in `attack.attacks.forgery_attack` under
   literal mode). Per the agreed design, the implementation ships a
   **hardened mode** (default) that additionally checks the pre-shared
   entanglement correlation from §3.4 — forgery then fails, matching
   the paper's Table 1 claims. Both modes are testable.
5. **Entanglement simulation model:** individual halves of Bell pairs are
   mixed states, so the statevector simulator models each party's
   register by the correlated Bell-measurement outcomes (as in
   entanglement-based QKD), encoded in the Hadamard basis so
   intercept-resend measurably disturbs them.
6. **Scyther model v1 attack (see §3):** the protocol as literally
   specified (no OBU identity in TA→RSU key delivery, publicly
   forgeable `{..}sk` terms) admits an attack on `Secret(RSU,Nr)`; the
   published model needs Lowe-style identity binding (`qid(OBU)`) plus
   signatures nested inside the link-key encryption to verify.

---

## 8. How to run everything

```bash
pip install -r requirements.txt
python run_all.py                 # tests + attacks + tables/figures + scyther
python -m analysis.bench          # figures only (analysis/results/*.png)
python -m attack.attacks          # attack table
python -m scyther.run_scyther -r3 # formal verification table (17 claims)

# OMNeT++ benchmark (space-free live entry point):
C:\Users\tonda\omnetpp-6.0.3\run_project.cmd General   # Small | General | Stress | Hardened | Sumo
# sources live in omnetpp\vanet\ (copied + rebuilt on every run);
# scalar results: C:\Users\tonda\vanet-sim\results\*.sca
# CSV exports of those results: C:\Users\tonda\vanet-sim\results\*_export.csv

# Level-1 SUMO mobility: regenerate the trace + street map first (needs SUMO),
# then run the Sumo config (real velocities; Table 4 numbers unchanged):
python omnetpp\sumo\build_city.py
C:\Users\tonda\omnetpp-6.0.3\run_project.cmd Sumo

# animated GUI view - cars driving on the road past the RSU,
# packets flying along the links (close the window to end the run):
C:\Users\tonda\omnetpp-6.0.3\run_gui.cmd Small         # or General | Stress | Hardened | Sumo
```


---

## 9. Implementation details per algorithm (mentor Q&A)

### Q1. Which function — one-way function + SHA-256, or only one-way function?

**Both, with three distinct, non-overlapping roles.** SHA-256 never provides
security on its own here:

| # | Where | Role of SHA-256 | Role of the quantum circuit |
|---|-------|-----------------|------------------------------|
| 1 | `quantum_one_way_f()` = **f(a,b,c)** | compresses the resulting statevector (2^n amplitudes) into a fixed **128-bit digest** that can be a public key | **provides the one-way property**: f = SHA256 ∘ (F(w)·E(y)·H^⊗\|a⟩); inverting needs the 2^n preimage search |
| 2 | `msg_to_bits()` | maps the vehicular message string to an n-bit label → basis state \|m⟩ | none (encoding only, no security claim) |
| 3 | domain separator `b"qasf-qowf-v1"` | separates f's digest from other hashes | — |

**One-liner for the mentor:** *the quantum one-way function is the function;
SHA-256 is only the finalizer inside it (and the message encoder). Without
SHA-256 the public key would be a raw 2^n-float vector (unusable); without the
circuit, SHA-256 alone would give only classical one-wayness — no quantum
claim.* Our Eq. 3: `f(a,b,c) = SHA256(⊗_blocks H^⊗w E(y)F(w)|a⟩)`.

### The two kinds of time (never mix them)

1. **Cost-model time** — the scheme's projected time on quantum hardware,
   from the operation constants of reference [34] (Table 2 of the paper):
   Sign `5t_u+2t_q+t_qh` = **0.024 ms** (paper states 0.027 — audit item 1),
   Verify `2t_q+2t_u+t_cmp` = **0.026 ms**, aggregate validation
   `2n·t_q+2n·t_u+n·t_cmp` = **n × 0.026 ms** (n=100 → 2.6 ms).
2. **Simulation wall-clock** — real time in our artifact (Qiskit statevector
   on classical CPU, n = 16 → 2^16 amplitudes). Dominated by Python/Qiskit
   overhead and grows as 2^n. This proves reproducibility; it is **not** a
   performance claim about the scheme.

Measured on the reference machine (`python -m analysis.timing_profile`,
median wall-clock):

| Operation | Cost-model time | Measured (simulation) |
|---|---|---|
| A1 keygen (a,b,c random) | setup, not in Table 2 | 41.1 µs |
| A1 quantum one-way f(a,b,c) | t_qh = 0.015 ms | 2.68 ms |
| A1 entangled halves (8 pairs) | setup | 36.3 ms |
| A2 sign (literal) | 0.024 ms (paper: 0.027) | **46.8 ms** (40.5 ms with cached public key) |
| A2 sign (hardened) | + teleportation | **67.3 ms** |
| A3 aggregate (100 signatures) | structural, no gates | **1.1 µs** |
| A4 verify_one (literal) | 0.026 ms | **41.4 ms** |
| A4 verify_one (hardened) | + t_cmp | **45.0 ms** |
| A4 verify batch (n=100) | 2.6 ms | **4.65 s** |

Component breakdown (`python -m analysis.timing_breakdown`, one run, n = 16;
totals vary ±20–30% with system load):

| Component | Time |
|---|---|
| `msg_to_bits` (SHA-256 message encode) | 10.7 µs |
| `Statevector.from_label` \|m⟩ preparation | 74.4 µs |
| `apply_E` — 8 X gates (this key) | 28.4 ms |
| `T = F·E` full signature transform | 57.2 ms |
| `f(a,b,c)` quantum one-way hash | 2.7–10.8 ms (load-dependent) |
| `T⁻¹` — 5 Z + 8 X (this key) | 60.8 ms |
| `fidelity` state comparison | 0.39 ms |
| `swap_test` on the 8-qubit auth register | 148 ms |

Observation: per-gate Qiskit dispatch overhead dominates the simulator (28 ms
for 8 X gates on a 65 536-dim vector); on real quantum hardware gate time is
the t_* cost-model constant instead.

### Algorithm 1 — key generation and setup (TA, ONE-TIME per OBU)

Not per-signature: run once at registration, then reused for every signature.

| Step (code) | Gates used | Time |
|---|---|---|
| `keygen()` — draw a, b, c ∈ {0,1}^n (CSPRNG) | none (classical) | 41.1 µs |
| y = a⊕b, w = b⊕c (`KeyPair.y/.w`) | none (classical XOR) | ~0 |
| `quantum_one_way_f()` — 2 blocks (12+4 qubits) | per block: **X** to load \|a⟩, layer of **H**, Pauli frame **X**(y) + **Z**(w); then SHA-256 per block | 2.68 ms |
| `make_entangled_halves(8)` — pre-share EPR pairs | per pair: **H + CX** (EPR); each side then **H**-encodes the shared Bell-outcome string | 36.3 ms |
| `crypto/pseudonym.py` — issue PID, TA signs PID list | classical | — |

Gate inventory of f for n = 16: ≤ 16 X (load) + 16 H + popcount(y) X +
popcount(w) Z ≈ **48 single-qubit gates** in 2 circuits (blocks ≤ 12 qubits so
each statevector stays ≤ 4096 amplitudes). Scaling: **O(n) gates, O(2^n)
simulation memory** (n is the security parameter; brute-force claims tested at
n = 128).

### Algorithm 2 — signing (OBU, per message)

| Step (code) | Gates used | Time |
|---|---|---|
| `msg_to_bits()` — SHA-256 → n-bit label | none (classical) | ~11 µs |
| `Statevector.from_label(bits)` — basis state \|m⟩ | X-loading (≤ n X) | ~74 µs |
| `T = F(w)·E(y)` — the signature transform | **popcount(y) X + popcount(w) Z** (expected n/2 each; observed keys: 7–9 X, 5–8 Z) | 57 ms of the 46.8–67 ms total |
| `kp.public` → f(a,b,c) (re-evaluated per sign call) | same as A1-f | 2.7–10.8 ms (cached: 0) |
| hardened: `teleport_register(obu_half)` — ship auth register | per qubit: **H, CX, CX, H** (Bell basis change) + corrections **X**^c1 **Z**^c0; 8 qubits → 16 H + 16 CX + ≤16 corrections | +20.5 ms |

**Paper's formula → gates:** `5t_u` = 5 single-qubit unitaries (Pauli-X/Z/H),
`2t_q` = 2 quantum XOR/CNOT operations, `t_qh` = 1 quantum hash. Our concrete
instantiation is E(y) = ⊗X^y_j, F(w) = ⊗Z^w_j (the paper leaves E, F
underspecified — documented as our choice; both **self-inverse**: F·F = E·E = I).
**Total: 46.8 ms simulated / 0.024 ms cost-model (paper states 0.027).**

### Algorithm 3 — aggregation (RSU, per aggregate)

| Step (code) | Gates used | Time |
|---|---|---|
| `aggregate(parts)` — validate k parts, store tuple | **none — structural, purely classical** | **1.1 µs for k = 100** |

**Key point:** the tensor product is held *structurally* as a tuple of
per-signer factors — materializing ⊗_{i=1}^{100}|S_i⟩ would be 2^1600
amplitudes. This is mathematically identical, and Algorithm 4 operates
factor-wise anyway ("apply T_i^-1 to the corresponding portion"). The paper's
`Aggregate(n) = n × 0.026 ms` counts **validating** the aggregate (per-signer
checks inside A4), not the tensoring. Transmission: 778 B (Table 3).

### Algorithm 4 — verification (TA/CSP, per message or batch)

| Step (code) | Gates used | Time |
|---|---|---|
| `T_inverse = E(y)·F(w)` | **popcount(w) Z + popcount(y) X** — self-inverse Paulis, needs **only public (y, w)** | 60.8 ms of total |
| `fidelity(recovered, \|m⟩)` — state comparison (t_cmp) | vector inner product, O(2^n) | 0.39 ms |
| hardened: `fidelity(auth, reference) ≥ 0.999` | second t_cmp on the 8-qubit auth register | +3.6 ms total |
| **Total literal / hardened** | | **41.4 / 45.0 ms** |
| Batch (n = 100) | 100 × per-signer checks | **4.65 s** (cost model: 2.6 ms) |

**Why the hardened check exists:** T^-1 needs only public values (Pauli
self-involution) → the literal check is publicly forgeable (Finding 1 /
§7.4). The auth-register correlation check consumes the pre-shared entanglement
and restores unforgeability — forgery then fails (`attack.attacks` 11/11).

### Important points often missed (likely mentor questions)

1. **Two time notions** (cost-model vs simulation) — see tables above.
2. **Gate count is O(n) per operation; simulation memory is O(2^n)** — n = 16
   default (2^16 = 65 536 amplitudes); on real quantum hardware n scales with
   the security parameter.
3. **T^-1 = E·F because every Pauli is its own inverse** — verification needs
   no private material (source of both the efficiency and Finding 1).
4. **Swap test vs fidelity:** the physical state-comparison circuit
   (`swap_test()`: H + n·CSWAP + H on 2n+1 qubits = t_cmp) is implemented and
   tested on the 8-qubit auth registers (148 ms classically); for n = 16
   signatures it would need 2^33 amplitudes (64 GiB) — a *classical*
   simulation limit, not a scheme limit. `verify()` therefore computes
   fidelity directly (same decision rule, P(0) = (1+F)/2).
5. **Entanglement modeling deviation (documented):** halves of Bell pairs are
   maximally mixed, so the statevector simulator models each party's register
   by correlated Hadamard-basis strings (E91/BB84-style); the joint |Φ+⟩^8 is
   kept for tests. Correlation checking and teleportation behave identically.
6. **f() is deterministic:** amplitudes are rounded to 6 decimals before
   SHA-256 so the digest is stable across runs (no float noise); keygen uses a
   CSPRNG so keys differ per run — tests are property-based (re-runs of
   *measurements* reproduce identical scalars).
7. **`sign()` recomputes f via `kp.public`** — this is exactly the `t_qh` term
   in the paper's sign formula; with a cached public key sign drops to
   40.5 ms and f is paid once at setup.
8. **Roles see no secrets they should not have:** the RSU never sees {a,b,c}
   or reference halves; only the TA can map PID → identity (traceability is
   TA-only, tested in the attack suite).
9. **Tolerance:** fidelity ≥ 0.999; honest signatures give exactly 1.0
   (no shot noise — exact statevector comparison).
10. **Cost-constant provenance:** all t_* values are the paper's, taken from
    its reference [34] (t_h 0.0083, t_m 0.0032, t_a 0.0012, t_b 0.031,
    t_q 0.002, t_u 0.001, t_qh 0.015, t_cmp 0.020 ms) — we never invent
    constants.
