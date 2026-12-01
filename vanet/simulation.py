"""VANET system-level simulation (paper Sections 3.9, 4, 6).

Models the four entities and the full protocol flow:

    setup (TA) -> sign (OBUs) -> aggregate (RSU) -> verify (CSP/TA)

Wall-clock timings per phase are recorded for the performance analysis
(Figs. 4-5 style measurements of sign/verify cost vs. payload size).
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from crypto.keys import KeyPair, keygen
from crypto.pseudonym import PseudonymAuthority
from crypto.signature import (
    AggregateSignature,
    ReferenceStore,
    SignaturePart,
    aggregate,
    make_entangled_halves,
    sign,
    verify,
)


@dataclass
class RoundResult:
    """Outcome of one VANET communication round."""

    round_id: int
    n_obus: int
    valid: bool
    per_signer: list[bool]
    sign_times_ms: list[float] = field(default_factory=list)
    aggregate_time_ms: float = 0.0
    verify_time_ms: float = 0.0
    setup_time_ms: float = 0.0
    signature_size: int = 0
    aggregate: AggregateSignature | None = None
    messages: list[str] = field(default_factory=list)


@dataclass
class VANETSimulator:
    """TA + k OBUs + RSU + CSP, as in the paper's system model (Fig. 1)."""

    n_obus: int = 46              # benchmark configuration of Section 6.1
    key_bits: int = 8             # message/key bit length for simulation
    auth_bits: int = 8            # entanglement register length
    hardened: bool = True

    # populated by setup()
    ta: PseudonymAuthority = field(default_factory=PseudonymAuthority)
    references: ReferenceStore = field(default_factory=ReferenceStore)
    keys: list[KeyPair] = field(default_factory=list)
    obu_registers: list = field(default_factory=list)
    _setup_ms: float = 0.0

    def setup(self, epoch: int = 1) -> float:
        """Algorithm 1: TA generates keys, PIDs and distributes entanglement.

        Returns setup time in milliseconds.
        """
        t0 = time.perf_counter()
        self.keys.clear()
        self.obu_registers.clear()
        self.references = ReferenceStore()
        for i in range(self.n_obus):
            identity = f"OBU-{i}"
            kp = keygen(n=self.key_bits, identity=identity)
            kp.pid = self.ta.issue(identity, epoch)
            obu_reg, ref, _joint = make_entangled_halves(self.auth_bits, kp.pid)
            self.references.put(kp.pid, ref)
            self.keys.append(kp)
            self.obu_registers.append(obu_reg)
        self._setup_ms = (time.perf_counter() - t0) * 1000
        return self._setup_ms

    def sign_phase(self, messages: list[str]) -> list[SignaturePart]:
        """Algorithm 2: each OBU signs its vehicular message."""
        parts: list[SignaturePart] = []
        for kp, reg, msg in zip(self.keys, self.obu_registers, messages):
            t0 = time.perf_counter()
            parts.append(sign(kp, msg, hardened=self.hardened, obu_half=reg))
            elapsed = (time.perf_counter() - t0) * 1000
            parts[-1].sign_time_ms = elapsed  # type: ignore[attr-defined]
        return parts

    def aggregate_phase(self, parts: list[SignaturePart]) -> tuple[AggregateSignature, float]:
        """Algorithm 3: RSU aggregates the k signatures."""
        t0 = time.perf_counter()
        agg = aggregate(parts)
        return agg, (time.perf_counter() - t0) * 1000

    def verify_phase(self, agg: AggregateSignature, messages: list[str]) -> tuple[dict, float]:
        """Algorithm 4: CSP/TA batch-verifies |S_agg>."""
        pubs = [kp.public for kp in self.keys]
        refs = {kp.pid: self.references.get(kp.pid) for kp in self.keys} \
            if self.hardened else None
        t0 = time.perf_counter()
        result = verify(agg, messages, pubs, references=refs)
        return result, (time.perf_counter() - t0) * 1000

    def run_round(self, round_id: int = 1,
                  messages: list[str] | None = None) -> RoundResult:
        """Full flow: sign -> aggregate -> verify for one time window."""
        if messages is None:
            messages = [f"speed={40 + i};loc=zone-{i % 10};ts={round_id}"
                        for i in range(self.n_obus)]

        parts = self.sign_phase(messages)
        agg, agg_ms = self.aggregate_phase(parts)
        result, ver_ms = self.verify_phase(agg, messages)

        return RoundResult(
            round_id=round_id,
            n_obus=self.n_obus,
            valid=result["valid"],
            per_signer=result["per_signer"],
            sign_times_ms=[getattr(p, "sign_time_ms", 0.0) for p in parts],
            aggregate_time_ms=agg_ms,
            verify_time_ms=ver_ms,
            setup_time_ms=self._setup_ms,
            signature_size=agg.size,
            aggregate=agg,
            messages=messages,
        )


def quick_demo() -> RoundResult:
    """Small default demo: 10 OBUs, one honest round."""
    sim = VANETSimulator(n_obus=10)
    sim.setup()
    return sim.run_round()
