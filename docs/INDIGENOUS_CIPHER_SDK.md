# Indigenous Cipher & `liboqs` Plugin SDK

Kavach-PQ is designed for **cryptographic agility** in air-gapped defence networks. Organizations such as DRDO, Scientific Analysis Group (SAG), or academic research partners can evaluate proprietary or national post-quantum algorithms alongside NIST standards without modifying Kavach-PQ source files.

## 1. Custom Python / Shared-Library Plugin Contract

Any local `.py` file can be passed to `--plugin <path>` in the CLI or loaded via `load_custom_provider_from_file(path)` if it implements:

1. A `create_provider()` factory function returning an object that satisfies `CryptoProvider`:
   - `@property def spec(self) -> AlgorithmSpec`
   - `def measure(self, message: bytes = b"...") -> CryptoBenchmarkResult`
2. See the working reference example at `src/kavach_pq/examples/sample_custom_cipher.py`.

### Wrapping a C/C++ Shared Library (`.so` / `.dll`)

Inside an air-gapped lab, replace the body of `measure()` with `ctypes` or `cffi` calls to your compiled cryptographic library:

```python
import ctypes
import time
from kavach_pq.crypto.base import AlgorithmSpec, CryptoBenchmarkResult

lib = ctypes.CDLL("/opt/secure-crypto/libindigenous_kem.so")
# Measure real keygen(), encap(), decap() timings and wire buffer sizes,
# then return CryptoBenchmarkResult(..., execution_mode="live-plugin").
```

## 2. Optional Native `liboqs-python` Integration

By default, Kavach-PQ executes pure-Python NIST FIPS 203 (`kyber-py`), FIPS 204 (`dilithium-py`), and `cryptography` (`X25519`, `Ed25519`, `RSA-2048`) so the proof-of-concept runs cleanly on Windows and Linux without requiring a C compiler.

If your environment has `liboqs` compiled and `liboqs-python` installed (`pip install -r requirements-liboqs.txt`), `providers.py` automatically detects `import oqs` and switches `ML-KEM`, `ML-DSA`, `SLH-DSA`, and `HQC-128` execution to `execution_mode="live-liboqs"`.
