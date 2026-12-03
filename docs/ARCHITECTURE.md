# Kavach-PQ Architecture (TRL-3)

## 1. Four-Layer Decoupled Design

Kavach-PQ separates cryptographic primitives, discrete-event network mechanics, electronic-warfare channel models, and migration scoring so each layer can evolve independently without rewriting simulator core logic.

1. **Layer 1 — Cryptographic Primitive & Wrapper Layer (`src/kavach_pq/crypto/`):**
   - `AlgorithmSpec` & `CryptoBenchmarkResult` (`base.py`) enforce a uniform measurement contract (`public_key_bytes`, `payload_bytes`, `keygen_ms`, `op_a_ms`, `op_b_ms`, `verified_roundtrip`, `execution_mode`).
   - `providers.py` routes calls dynamically:
     - Uses native `liboqs` (`oqs.KeyEncapsulation` / `oqs.Signature`) automatically when `liboqs-python` and its C shared library are installed (`execution_mode="live-liboqs"`).
     - Uses pure-Python FIPS 203 (`kyber_py.ml_kem`) and FIPS 204 (`dilithium_py.ml_dsa`) plus `cryptography` (`X25519`, `Ed25519`, `RSA-2048`) out-of-the-box (`execution_mode="live-pure-python-fips"` / `"live-cryptography"`).
     - Combines `X25519` + `ML-KEM-768` via `HKDF-SHA256` for genuine hybrid key agreement (`1,216 B` public key, `1,120 B` ciphertext).
     - Uses explicitly tagged `nist-spec-profile` metadata for `SLH-DSA-SHA2-128s` and `HQC-128` whenever the optional native `liboqs` binary is absent.
   - `plugin_loader.py` imports local Python plugins exposing `create_provider()` for indigenous or proprietary schemes.

2. **Layer 2 — Discrete-Event Network Engine (`src/kavach_pq/sim/engine.py` & `topologies/profiles.py`):**
   - `build_tactical_graph()` constructs directed `NetworkX` graphs (`mesh`, `star_relay`, `swarm_tree`, `ring_mesh`) with node 0 acting as Command Post.
   - Handshake wire payloads (`wire_bytes`) split into `ceil(wire_bytes / (mtu_bytes - frame_overhead_bytes))` radio frames.
   - Each frame incurs serialization delay (`frame_bits / bitrate_bps`), propagation delay (`rtt_ms / 2`), and ARQ retry delays (`arq_ack_timeout_ms`) across each hop along the shortest path.
   - Group re-keying models concurrent transmission across all remaining non-revoked nodes contending for the Command Post radio transmitter (`simpy.Resource(capacity=1)`), exposing multi-node re-keying congestion.
   - `CPU_SCALE_FACTORS` scale host compute times to target embedded processors (`host_x86=1.0`, `arm_cortex_a53=4.5`, `fpga_softcore=9.0`, `arm_cortex_m4=28.0`) as baseline estimates pending Service SDR calibration.

3. **Layer 3 — Contested Battlefield & EW Impairment (`src/kavach_pq/sim/ew_channel.py`):**
   - `GilbertElliottChannel` models correlated burst packet errors using a two-state (`GOOD` / `BAD`) Markov chain parameterized by `mean_loss_rate` and `burst_correlation`.
   - Overlays periodic RF jamming pulses (`jamming_duty_cycle`, `jamming_period_ms`, `jamming_drop_prob`).

4. **Layer 4 — Analytics, Scoring & Playbook Layer (`sim/metrics.py`, `reporting/playbook.py`, `app.py`):**
   - **Migration Readiness Score (`MRS`, 0–100):**
     - `40%` Handshake completion survival under EW
     - `25%` Normalized group re-keying convergence speed
     - `20%` Control-plane airtime efficiency
     - `15%` Post-quantum security tier (`0` for classical, scaled `0.55–1.0` for NIST PQC / Hybrid Level 3+)
   - Sensitivity sweep engine (`0%` to `40%` burst loss) locates non-linear handshake collapse thresholds.
   - Exports reproducible Markdown playbooks and CSV telemetry.

## 2. Roadmap Scope (TRL-3 to TRL-7)

- **Current (TRL-3):** Local CLI, pytest suite, offline Streamlit dashboard, live pure-Python FIPS 203/204 + hybrid crypto, local plugin loader, and SimPy/Gilbert-Elliott kernel.
- **Planned (Phase 1–5, TRL 4–7):** Phase-1 parameter lock with Service Nodal Officers, native `liboqs` hardened OCI packaging, real SDR link-trace replay ingestion, 100+ node parallel multiprocessing sweeps, and Corps of Signals / MCTE User Acceptance Testing.
