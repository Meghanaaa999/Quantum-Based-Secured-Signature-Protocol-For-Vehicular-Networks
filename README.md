# Secure Quantum Aggregate Signature Scheme for VANETs

Implementation of:

> S. Prajapat, D. Kumar, M. S. Hossain, "Secure quantum aggregate signature scheme
> for vehicular ad-hoc networks", *Vehicular Communications* 56 (2025) 100974.
> https://doi.org/10.1016/j.vehcom.2025.100974

## System model

| Entity | Role |
|--------|------|
| **TA**  | Trusted Authority: generates quantum key pairs, distributes entangled pairs, traces pseudonyms, verifies |
| **OBU** | On-Board Unit (vehicle): signs vehicular messages `m_i` producing quantum signature `\|S_i⟩` |
| **RSU** | Roadside Unit: collects signatures, builds aggregate `\|S_agg⟩`, forwards to CSP |
| **CSP** | Cloud Service Provider: stores logs, batch-verifies aggregate signatures |

## Scheme (paper Section 4)

1. **Setup (Alg. 1)** — TA: `K_priv_i = {a_i, b_i, c_i}`, `K_pub_i = f(a_i, b_i, c_i)`;
   entanglement shared TA↔OBU and OBU↔RSU.
2. **Sign (Alg. 2)** — `|φ_i⟩ = |m_i⟩ ⊗ |α_i⟩`, `|α_i⟩ = σx^ai σz^bi σx^ci |0⟩`,
   `|S_i⟩ = T_i(|m_i⟩) = E(a_i ⊕ b_i) ⊗ F(b_i ⊕ c_i)`.
3. **Aggregate (Alg. 3)** — `|S_agg⟩ = ⊗_i |S_i⟩` or compressed `F(|S_1⟩,…,|S_k⟩)`.
4. **Verify (Alg. 4)** — for each `i`: `T_i^{-1}(|S_i⟩) ?= |m_i⟩`; accept iff all pass.

## Layout

```
quantum/    qubits, Pauli gates, Bell states, teleportation, BB84, measurement
crypto/     keygen, signing, aggregation, verification, pseudonym/tracing
vanet/      TA / OBU / RSU / CSP discrete-event simulation
attack/     informal-security attack suite (9 attacks from Section 5.2)
analysis/   benchmarks, Tables 1-3, Figs. 4-9
scyther/    SPDL model for formal verification (Section 5.3)
omnetpp/    OMNET++ classical-channel simulation (Section 6.1)
tests/      pytest suite
```

## Quick start

```bash
pip install -r requirements.txt
python run_all.py               # full pipeline: tests + attacks + tables/figures + Scyther
pytest tests/ -q                # correctness + security tests (36 tests)
python -m analysis.bench        # performance tables & Figs. 4-9 -> analysis/results/
python -m attack.attacks        # informal security analysis table (11 attacks)
python -m scyther.run_scyther   # formal verification claim table (Scyther)
omnetpp\build_and_run.bat       # OMNeT++ 46-OBU network benchmark
```

See `REPORT.md` for the reproduction results and documented deviations
from the paper's stated numbers.

