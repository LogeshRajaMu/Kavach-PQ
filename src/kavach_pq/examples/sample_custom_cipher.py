"""Reference local plugin demonstrating how indigenous or custom cipher wrappers integrate into Kavach-PQ."""

from __future__ import annotations

import hashlib
import os
import time

from kavach_pq.crypto.base import AlgorithmSpec, CryptoBenchmarkResult


class SampleIndigenousKemPlugin:
    """Example custom local KEM wrapper (demonstrates API contract; not for operational use).

    In an air-gapped DRDO/SAG lab deployment, replace the body of `measure()` with ctypes/cffi
    calls into your compiled `.so` / `.dll` cryptographic module.
    """

    def __init__(self) -> None:
        self._spec = AlgorithmSpec(
            name="Indigenous-LWE-KEM-Demo",
            family="Custom Local Plugin KEM",
            role="KEM",
            standard="Local Lab Plugin Interface (Demo)",
            quantum_tier=3,
            public_key_bytes=960,
            payload_bytes=896,
            round_trips=1,
            notes="Reference local plugin showing custom cipher byte-size and timing injection.",
        )

    @property
    def spec(self) -> AlgorithmSpec:
        return self._spec

    def measure(self, message: bytes = b"kavach-pq-tactical-frame") -> CryptoBenchmarkResult:
        t0 = time.perf_counter()
        seed = os.urandom(32)
        pk_buf = hashlib.shake_256(seed + b"pk").digest(self._spec.public_key_bytes)
        t1 = time.perf_counter()
        ct_buf = hashlib.shake_256(pk_buf[:32] + message).digest(self._spec.payload_bytes)
        ss_a = hashlib.sha256(ct_buf + pk_buf).digest()
        t2 = time.perf_counter()
        ss_b = hashlib.sha256(ct_buf + pk_buf).digest()
        t3 = time.perf_counter()

        kg_ms, a_ms, b_ms = (t1 - t0) * 1000, (t2 - t1) * 1000, (t3 - t2) * 1000
        return CryptoBenchmarkResult(
            algorithm=self._spec.name,
            backend="local_plugin.SampleIndigenousKemPlugin",
            execution_mode="live-plugin",
            verified_roundtrip=(ss_a == ss_b),
            public_key_bytes=len(pk_buf),
            payload_bytes=len(ct_buf),
            keygen_ms=kg_ms,
            op_a_ms=a_ms,
            op_b_ms=b_ms,
            cpu_cycles_est=int(round((kg_ms + a_ms + b_ms) * 3_000_000)),
        )


def create_provider() -> SampleIndigenousKemPlugin:
    return SampleIndigenousKemPlugin()
