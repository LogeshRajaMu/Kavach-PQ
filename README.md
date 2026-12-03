# Kavach-PQ

**Quantum-Safe Key Management & Tactical Network Migration Simulator**  
*Status: Technology Readiness Level 3 (TRL-3) — Active Local Software Proof-of-Concept*

Kavach-PQ is a pure-software, offline discrete-event network simulator and decision-support tool built to test Post-Quantum Cryptography (PQC) key-management transitions across constrained defence tactical networks before modifying physical radios or procuring specialized testbeds.

![Kavach-PQ Four-Layer Architecture](docs/images/arch_diagram.png)

---

## Why Kavach-PQ Exists

Military tactical links—such as narrowband VHF/UHF combat net radios, high-latency SatCom backhauls, and multi-hop UAV command-and-control (C2) meshes—still rely on classical RSA and ECC cryptography. Adversaries already intercept encrypted traffic for future quantum decryption ("Harvest Now, Decrypt Later").

Standardized post-quantum algorithms (**NIST FIPS 203 ML-KEM**, **FIPS 204 ML-DSA**, and **FIPS 205 SLH-DSA**) carry public keys, ciphertexts, and signatures that are **15x to over 100x larger** than ECC. On low-bandwidth or contested links, large payloads split across dozens of radio frames. Under Electronic Warfare (EW) burst loss or periodic jamming, losing a single fragment triggers ARQ retransmissions, handshake timeouts, and group re-keying storms.

**Kavach-PQ** provides a zero-hardware, air-gapped digital twin so signal planners and cyber teams can measure those failure thresholds in software first.

![NIST PQC Artifact Sizes vs Tactical MTU](docs/images/mtu_chart.png)

---

## What This TRL-3 Prototype Implements

- **Live Cryptographic Execution & Wire Telemetry (`src/kavach_pq/crypto/`):**
  - Classical baselines via `cryptography`: `X25519`, `Ed25519`, `RSA-2048`
  - Pure-Python NIST FIPS 203 & 204 implementations via `kyber-py` & `dilithium-py`: `ML-KEM-512/768/1024`, `ML-DSA-44/65/87`
  - Real HKDF-combined transition hybrid KEM: `Hybrid-X25519-ML-KEM-768` (`1,216 B` PK, `1,120 B` CT)
  - Automatic native `liboqs-python` detection when the `liboqs` shared C library is installed, with explicit specification-profile labeling (`nist-spec-profile`) for `SLH-DSA-SHA2-128s` and `HQC-128` when `liboqs` C binaries are absent
  - Pluggable local provider loader (`plugin_loader.py` + `sample_custom_cipher.py`) demonstrating how indigenous DRDO/SAG ciphers integrate locally
- **SimPy Discrete-Event Network Kernel (`src/kavach_pq/sim/engine.py`):**
  - Multi-hop routing over directed `NetworkX` tactical topologies (`Manpack VHF/UHF Mesh`, `High-Altitude Border SatCom`, `UAV Swarm C2 Relay`, `Naval Line-of-Sight Link`)
  - Exact MTU packet fragmentation, serialization/propagation delays, ARQ fragment retries, concurrent command-radio group re-keying contention, and hardware-normalized CPU scaling presets (`host_x86`, `arm_cortex_a53`, `arm_cortex_m4`, `fpga_softcore`)
- **Contested EW Channel Model (`src/kavach_pq/sim/ew_channel.py`):**
  - Parameterized two-state Gilbert-Elliott Markov burst packet loss + periodic RF jamming duty cycles
- **Composite Migration Readiness Score & Playbooks (`src/kavach_pq/reporting/`):**
  - Transparent `0–100` scoring combining handshake survival (`40%`), group re-keying convergence (`25%`), control-plane airtime efficiency (`20%`), and quantum security tier (`15%`)
  - Automated Markdown and CSV Migration Playbook exports
- **Offline Command Dashboard (`app.py`) & CLI (`src/kavach_pq/cli.py`):**
  - Interactive Streamlit dashboard for side-by-side comparison, 0–40% burst-loss collapse-cliff sweeps, topology inspection, and report downloads

---

## Quickstart (Local Offline Setup)

### 1. Create Environment & Install Dependencies

Using `uv` (recommended) or `pip` with Python 3.11+:

```bash
git clone https://github.com/LogeshRajaMu/Kavach-PQ.git
cd Kavach-PQ

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
# source .venv/bin/activate

pip install -r requirements.txt
pip install --no-deps -e .
```

*(Optional)* For native C-level `liboqs` execution on Linux/macOS/Docker, build `liboqs` and install `requirements-liboqs.txt`. See [docs/INDIGENOUS_CIPHER_SDK.md](docs/INDIGENOUS_CIPHER_SDK.md).

### 2. Run Automated Tests

```bash
pytest -v
```

### 3. Run CLI Benchmarks & Tactical Simulations

```bash
# 1) Benchmark live cryptographic primitives + sample local plugin
python -m kavach_pq benchmark --plugin src/kavach_pq/examples/sample_custom_cipher.py

# 2) Simulate Manpack VHF/UHF Mesh under 8% burst loss & 10% jamming duty cycle
python -m kavach_pq simulate --profile manpack_vhf_uhf --loss 0.08 --jam-duty 0.10 --trials 30

# 3) Sweep 0%-40% burst loss to expose handshake collapse thresholds
python -m kavach_pq sweep --profile manpack_vhf_uhf --jam-duty 0.10 --trials 25

# 4) Export Markdown & CSV Migration Playbook
python -m kavach_pq playbook --profile manpack_vhf_uhf --loss 0.08 --jam-duty 0.10 --out-dir outputs
```

### 4. Launch the Offline Interactive Dashboard

```bash
streamlit run app.py --browser.gatherUsageStats false
```

### 5. Air-Gapped Container Build (Optional)

```bash
docker build -t kavach-pq:trl3 .
docker run --rm -p 8501:8501 --network none kavach-pq:trl3
```

---

## Sample Verified TRL-3 Findings (`Manpack VHF/UHF Mesh`, 19.2 kbps, MTU 256 B)

Measured locally on Python 3.14 (`seed=42`, `10%` jamming duty cycle; full tables in [docs/TRL3_VALIDATION_REPORT.md](docs/TRL3_VALIDATION_REPORT.md)):

- At **8% burst loss (`30` trials)**:
  - `X25519` (`64 B`, 1 frame): `100.0%` survival, `340.9 ms` mean latency, `605.9 ms` group re-key convergence, MRS `84.1`
  - `Hybrid-X25519-ML-KEM-768` (`2,336 B`, 10 frames): `100.0%` survival, `3,447.1 ms` mean latency, `15,071.3 ms` re-key convergence, MRS `83.9` (`Ready (Recommended)`)
  - `ML-DSA-65` (`5,261 B`, 22 frames): `86.7%` survival, `8,286.4 ms` mean latency, `34,991.9 ms` re-key convergence, MRS `59.4` (`Constrained (High EW Risk)`)
- Under **40% burst loss sweep (`25` trials)**:
  - `ML-DSA-65` handshake completion drops to **`40.0%`** (MRS `38.8`, `Unsuitable`), whereas `ML-KEM-768` and `Hybrid-X25519-ML-KEM-768` retain **`76.0%`** survival, demonstrating why signature and framing choices must be stress-tested per tactical profile before hardware rollout.

---

## Documentation Index

- [Architecture & Discrete-Event Model](docs/ARCHITECTURE.md)
- [Tactical Link Profiles & Calibration Notes](docs/TACTICAL_PROFILES.md)
- [Indigenous Cipher & `liboqs` Plugin SDK](docs/INDIGENOUS_CIPHER_SDK.md)
- [TRL-3 Validation & Verification Report](docs/TRL3_VALIDATION_REPORT.md)

---

## Author & License

- **Innovator:** Logesh Raja Mu (`mulogeshraja@gmail.com`)
- **Program Alignment:** Proposed under the **iDEX Open Challenge** (Department of Defence Production, Ministry of Defence, Government of India)
- **License:** [Apache-2.0](LICENSE)
