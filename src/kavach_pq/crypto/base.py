"""Abstract cryptographic provider contracts and verified wire-size schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class AlgorithmSpec:
    """Static metadata and wire footprint for a cryptographic scheme."""

    name: str
    family: str
    role: str  # "KEM" or "SIG"
    standard: str
    quantum_tier: int  # 0=classical, 1=hybrid/level1, 3=NIST L3, 5=NIST L5
    public_key_bytes: int
    payload_bytes: int  # ciphertext bytes for KEM, signature bytes for SIG
    round_trips: int = 1
    notes: str = ""


@dataclass(frozen=True)
class CryptoBenchmarkResult:
    """Empirical timing and payload telemetry from executing a provider."""

    algorithm: str
    backend: str
    execution_mode: str  # "live-liboqs", "live-pure-python-fips", "live-cryptography", "live-plugin", "nist-spec-profile"
    verified_roundtrip: bool
    public_key_bytes: int
    payload_bytes: int
    keygen_ms: float
    op_a_ms: float  # encapsulate or sign
    op_b_ms: float  # decapsulate or verify
    cpu_cycles_est: int
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def total_wire_bytes(self) -> int:
        return self.public_key_bytes + self.payload_bytes

    @property
    def total_compute_ms(self) -> float:
        return self.keygen_ms + self.op_a_ms + self.op_b_ms


class CryptoProvider(Protocol):
    """Unified interface for NIST, hybrid, classical, liboqs, and indigenous plugins."""

    @property
    def spec(self) -> AlgorithmSpec:
        ...

    def measure(self, message: bytes = b"kavach-pq-tactical-frame") -> CryptoBenchmarkResult:
        """Execute keygen and encap/decap or sign/verify and return measured metrics."""
        ...
