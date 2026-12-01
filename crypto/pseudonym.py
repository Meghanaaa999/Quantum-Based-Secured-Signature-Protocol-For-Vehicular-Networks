"""Pseudo-identities and conditional traceability (paper abstract, Sec. 1, 5.2).

Vehicles sign with unlinkable pseudo-identities (PIDs); only the TA can map
a PID back to the real OBU identity ("self-certified public keys and internal
logs", Section 5.2).
"""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass, field


@dataclass
class PseudonymAuthority:
    """TA-side PID issuance and tracing table."""

    # pid -> (real identity, epoch, keygen seed material)
    bindings: dict[str, tuple[str, int, bytes]] = field(default_factory=dict)
    epoch_seconds: int = 60
    _counter: int = 0

    def issue(self, identity: str, epoch: int) -> str:
        """Issue an unlinkable pseudo-identity for (identity, epoch).

        Different epochs yield unrelated PIDs; two PIDs from different
        vehicles are computationally indistinguishable without the table.
        """
        self._counter += 1
        raw = f"{identity}|{epoch}|{secrets.token_bytes(16)}|{self._counter}"
        pid = "PID-" + hashlib.sha256(raw.encode()).hexdigest()[:16]
        self.bindings[pid] = (identity, epoch, raw.encode())
        return pid

    def trace(self, pid: str) -> str | None:
        """TA-only: map a pseudo-identity back to the real vehicle."""
        entry = self.bindings.get(pid)
        return entry[0] if entry else None

    def is_linked(self, pid_a: str, pid_b: str) -> bool:
        """Whether two PIDs belong to the same identity (only TA can know)."""
        ea, eb = self.bindings.get(pid_a), self.bindings.get(pid_b)
        if ea is None or eb is None:
            return False
        return ea[0] == eb[0]
