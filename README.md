# Quantum Secure Signatues Protocol For Vehicular Networks
<div align="center"

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Qiskit](https://img.shields.io/badge/Qiskit-1.0%2B-6929C4?logo=qiskit&logoColor=white)](https://www.ibm.com/quantum/qiskit)
[![OMNeT++](https://img.shields.io/badge/OMNeT%2B%2B-6.0.3-00599C)](https://omnetpp.org/)
[![SUMO](https://img.shields.io/badge/Mobility-Eclipse%20SUMO-2E7D32)](https://eclipse.dev/sumo/)
[![Scyther](https://img.shields.io/badge/Formal%20Verification-Scyther%201.3.0-informational)](https://people.cispa.io/cas.cremers/scyther/)
[![Tests](https://img.shields.io/badge/Tests-43%2F43%20Passing-brightgreen)](#)


</div>

---

## 📖 Overview

Vehicular Ad-Hoc Networks (VANETs) require ultra-low-latency authentication that can withstand both high-density traffic bursts and future quantum adversaries. 

This repository bridges **quantum circuit simulation**, **automated formal security proofs**, **adversarial attack testing**, and **realistic vehicular network simulation** in one reproducible pipeline.

### ✨ Key Highlights

- ⚛️ **Quantum Cryptographic Engine:** Full Qiskit-backed implementation of Pauli transformations, Bell-state entanglement, quantum teleportation, BB84 QKD, swap tests, and batch aggregate verification.
- 🛡️ **Multi-Layer Security Validation:** Verified against **11 classical & quantum attacks** (100% blocked) and formally proven in **Scyther** (**17/17 claims verified** across up to 2.18M explored states).
- ⚡ **Low Overhead at Scale:** Achieves **0.024 ms** signing, **2.60 ms** batch verification for 100 signatures, and **778 bytes** communication overhead—outperforming prior state-of-the-art schemes by up to **42.4%**.
- 🚘 **Realistic VANET & Mobility Simulation:** 46-OBU IEEE 802.11p (DSRC) simulation in **OMNeT++** with optional **hardened entanglement-check mode** and **Level-1 Eclipse SUMO** vehicular velocity traces.
- 📊 **One-Command Reproducibility:** Automated pipeline (`run_all.py`) regenerating unit tests, attack reports, formal proofs, benchmark tables, and publication-ready figures.

---

## 🏗️ System Architecture

```text
                       ┌──────────────────────────┐
                       │   Trusted Authority (TA) │
                       │  KeyGen · Trace · Verify │
                       └────────────┬─────────────┘
                                    │ Entangled Pairs & Keys
            ┌───────────────────────┼───────────────────────┐
            ▼                       ▼                       ▼
     ┌─────────────┐         ┌─────────────┐         ┌─────────────┐
     │   OBU #1    │         │   OBU #2    │   ...   │   OBU #46   │
     │  Sign |S₁⟩  │         │  Sign |S₂⟩  │         │  Sign |S₄₆⟩ │
     └──────┬──────┘         └──────┬──────┘         └──────┬──────┘
            └───────────────────────┼───────────────────────┘
                                    │ DSRC / IEEE 802.11p
                                    ▼
                       ┌──────────────────────────┐
                       │    Roadside Unit (RSU)   │
                       │  Aggregate |S_agg⟩ = ⊗|Sᵢ⟩│
                       └────────────┬─────────────┘
                                    │
                                    ▼
                       ┌──────────────────────────┐
                       │Cloud Service Provider(CSP)│
                       │ Batch Verify & Log Store │
                       └──────────────────────────┘
```

| Entity | Role in Protocol |
| :--- | :--- |
| **🏛️ TA** (Trusted Authority) | Generates private/public quantum keys, distributes entangled pairs, resolves vehicle pseudonyms for traceability, and performs verification. |
| **🚗 OBU** (On-Board Unit) | Signs real-time vehicular beacons $m_i$ using Pauli operations to output quantum signatures $\Vert{}S_i\rangle$. |
| **📡 RSU** (Roadside Unit) | Collects signatures within a sliding window, aggregates them into $\Vert{}S_{\text{agg}}\rangle$, and relays them upstream. |
| **☁️ CSP** (Cloud Service Provider) | Stores vehicular communication logs and executes batch verification on aggregated signatures. |

---

## 🔐 Protocol Workflow

1. **🔑 Setup (Algorithm 1):** The TA generates private keys $K_{\text{priv},i} = \{a_i, b_i, c_i\}$ and public keys $K_{\text{pub},i} = f(a_i, b_i, c_i)$ via a quantum one-way function, then distributes entangled pairs across TA $\leftrightarrow$ OBU and OBU $\leftrightarrow$ RSU.
2. **✍️ Signing (Algorithm 2):** Each OBU prepares $\vert{}\phi_i\rangle = \vert{}m_i\rangle \otimes \vert{}\alpha_i\rangle$ where $\vert{}\alpha_i\rangle = \sigma_x^{a_i}\sigma_z^{b_i}\sigma_x^{c_i}\vert{}0\rangle$, producing the quantum signature $\vert{}S_i\rangle = T_i(\vert{}m_i\rangle) = E(a_i \oplus b_i) \otimes F(b_i \oplus c_i)$.
3. **📦 Aggregation (Algorithm 3):** The RSU combines $k$ individual signatures into a single aggregate state $\vert{}S_{\text{agg}}\rangle = \bigotimes_{i=1}^k \vert{}S_i\rangle$ (or compressed form).
4. **✅ Batch Verification (Algorithm 4):** The TA/CSP applies the inverse transform $T_i^{-1}(\vert{}S_i\rangle) \stackrel{?}{=} \vert{}m_i\rangle$ across the batch, accepting the aggregate if and only if every constituent signature validates.

---

## 📊 Verification & Benchmark Results

### 🛡️ Security & Correctness Scorecard

| Evaluation Suite | Outcome | Key Details |
| :--- | :---: | :--- |
| **Unit & Scheme Tests (`pytest`)** | ✅ `43 / 43` | Validates Pauli gates, teleportation, BB84, signing, aggregation, and VANET simulation. |
| **Informal Security Suite** | ✅ `11 / 11` | Blocks modification, forgery, impersonation, replay, measurement, cloning, entanglement hijacking, brute force ($2^{128}$), MITM (BB84 QBER), privacy leakage, and unauthorized tracing. |
| **Scyther Formal Verification** | ✅ `17 / 17` | Verified at `-r 3` and confirmed at `-r 5` (up to **2.18M states/claim**, `failed = 0`). Includes `vanetqas_v1_broken.spdl` documenting the identity-binding fix. |
| **BB84 & MITM Detection** | ✅ `100%` | `~49.15%` sifting efficiency (`0.0%` clean QBER); `100%` MITM detection at $\ge 46$ qubits (`~21–23%` QBER under eavesdropping). |
| **OMNeT++ + SUMO Simulation** | ✅ Verified | `Small`, `General`, `Stress`, `Hardened`, and `Sumo` (Krauss car-following model, 46 OBUs) all complete cleanly. |

### ⚡ Performance Comparison vs. Prior Schemes

| Scheme | Sign Time (ms) | Verify Time (ms) | 100-Sig Aggregate (ms) | Comm. Overhead (Bytes) | Cost Reduction by Proposed |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Wang et al.** | 0.0377 | 0.0543 | 3.79 | 3,392 | **42.4%** |
| **Zhu et al.** | 0.0281 | 0.0413 | 4.14 | 1,280 | **23.6%** |
| **Zhou et al.** | 0.0262 | 0.0413 | 3.50 | 1,280 | **21.5%** |
| **Yue et al.** | 0.0198 | 0.0413 | 3.98 | 1,440 | **13.3%** |
| **Li et al.** | 0.0210 | 0.0381 | 3.49 | 1,440 | **10.3%** |
| **✨ Proposed (VANET-QAS)** | **0.0240** | **0.0260** | **2.60** | **778** | — |

### 🖼️ Visual Outputs

<p align="center">
  <img src="analysis/results/fig7_aggregate100.png" width="48%" alt="100-Signature Aggregate Verification Time"/>
  <img src="analysis/results/fig8_comm_overhead.png" width="48%" alt="Communication Overhead Comparison"/>
</p>
<p align="center">
  <img src="analysis/results/fig_bb84_mitm.png" width="48%" alt="BB84 and MITM QBER Analysis"/>
  <img src="omnetpp/qtenv_screenshot.png" width="48%" alt="OMNeT++ 46-OBU VANET Simulation"/>
</p>

---

## 📁 Repository Structure

```text
.
├── quantum/               # Qubits, Pauli gates, Bell states, teleportation, BB84, swap test
├── crypto/                # Keygen, signing, aggregation, verification, pseudonym tracing
├── vanet/                 # Discrete-event Python simulation (TA / OBU / RSU / CSP)
├── attack/                # 11-attack informal security suite (Paper §5.2)
├── analysis/              # Cost formulas, benchmarks, Tables 1-3 & Figs. 4-9 -> results/
├── scyther/               # SPDL protocol models (vanetqas.spdl), runner, Scyther 1.3.0
├── omnetpp/               # OMNeT++ 46-OBU DSRC network simulation & SUMO city builder
├── tests/                 # Pytest correctness & security test suite (43 tests)
├── project_results.ipynb  # Interactive Jupyter notebook with full plots & walkthroughs
├── run_all.py             # End-to-end automated reproduction pipeline
├── REPORT.md              # Detailed reproduction report, mentor Q&A & paper deviations
└── requirements.txt       # Python dependencies
```

---

## 🚀 Quick Start

### 1. Prerequisites

- **Python 3.10+** (required)
- **[OMNeT++ 6.0.3](https://omnetpp.org/)** *(optional — for classical DSRC network simulation)*
- **[Eclipse SUMO](https://eclipse.dev/sumo/)** *(optional — to regenerate vehicular mobility traces)*

### 2. Installation

```bash
git clone [https://github.com/](https://github.com/)<your-username>/<your-repo-name>.git
cd <your-repo-name>
pip install -r requirements.txt
```

### 3. Run the Complete Pipeline

Executes unit tests, the 11-attack suite, performance benchmarks (generating all charts in `analysis/results/`), and Scyther formal verification:

```bash
python run_all.py
```

> **Tip:** Skip heavy stages with flags: `python run_all.py --skip-bench --skip-scyther`

### 4. Run Individual Modules

```bash
# Run all 43 correctness & security unit tests
pytest tests/ -q

# Run the 11-attack informal security analysis
python -m attack.attacks

# Regenerate benchmark tables & Figures 4-9 -> analysis/results/
python -m analysis.bench

# Run Scyther formal verification (Section 5.3)
python -m scyther.run_scyther -r 3
```

### 5. Run OMNeT++ & SUMO Simulations (Windows / MinGW)

```bat
:: Run the 46-OBU benchmark (configs: Small | General | Stress | Hardened | Sumo)
omnetpp\build_and_run.bat General

:: Optional: Regenerate Level-1 SUMO mobility traces and run with real vehicle velocities
python omnetpp\sumo\build_city.py
omnetpp\build_and_run.bat Sumo
```

For animated GUI mode (`run_gui.cmd` / `run_gui.sh`) and manual MinGW build steps, see [`omnetpp/README.md`](omnetpp/README.md).

---

## 📚 Detailed Documentation

- 📓 **[`project_results.ipynb`](project_results.ipynb):** Interactive notebook showcasing live execution outputs and generated plots.
- 📡 **[`omnetpp/README.md`](omnetpp/README.md):** Deep dive into the DSRC channel model, hardened entanglement-check mode, and SUMO trace integration.


