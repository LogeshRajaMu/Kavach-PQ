# TRL-3 Validation & Verification Report

This report records verified results observed directly from running the TRL-3 `Kavach-PQ` codebase (`v0.3.0`) on Python 3.14.6 (`Windows x86_64`, `seed=42`).

## 1. Automated Test Verification (`pytest -v`)

All **11 unit and integration tests** passed in `0.93s`:
- `tests/test_cli.py`: CLI subcommands (`benchmark`, `simulate`, `sweep`, `playbook`)
- `tests/test_crypto_providers.py`: Exact NIST FIPS 203/204/205 & HQC byte lengths, live cryptographic round-trips (`X25519`, `Ed25519`, `RSA-2048`, `ML-KEM-512/768/1024`, `Hybrid-X25519-ML-KEM-768`, `ML-DSA-44/65/87`), and local plugin loading (`sample_custom_cipher.py`)
- `tests/test_ew_channel.py`: Seeded Gilbert-Elliott reproducibility, zero-loss baseline, and periodic jamming duty cycle
- `tests/test_sim_engine.py`: Multi-frame MTU fragmentation and heavy-EW degradation comparison
- `tests/test_metrics_and_playbook.py`: MRS bounds (`0–100`), sensitivity sweep coverage, and Markdown/CSV playbook generation
- Streamlit dashboard verification (`AppTest.from_file('app.py')`): Passed with zero runtime exceptions.

## 2. Cryptographic Wire Size & Execution Benchmark

Command executed:
```bash
python -m kavach_pq benchmark --plugin src/kavach_pq/examples/sample_custom_cipher.py
```

| Algorithm | Execution Mode | PK (B) | CT / Sig (B) | Total Wire (B) | Host Compute (ms) | Round-Trip OK |
| :--- | :--- | ---: | ---: | ---: | ---: | :---: |
| `X25519` | `live-cryptography` | 32 | 32 | 64 | 4.168 | True |
| `Ed25519` | `live-cryptography` | 32 | 64 | 96 | 0.408 | True |
| `RSA-2048` | `live-cryptography` | 294 | 256 | 550 | 14.923 | True |
| `ML-KEM-512` | `live-pure-python-fips` | 800 | 768 | 1,568 | 8.663 | True |
| `ML-KEM-768` | `live-pure-python-fips` | 1,184 | 1,088 | 2,272 | 12.781 | True |
| `ML-KEM-1024` | `live-pure-python-fips` | 1,568 | 1,568 | 3,136 | 19.312 | True |
| `Hybrid-X25519-ML-KEM-768` | `live-pure-python-fips` | 1,216 | 1,120 | 2,336 | 13.392 | True |
| `ML-DSA-44` | `live-pure-python-fips` | 1,312 | 2,420 | 3,732 | 31.640 | True |
| `ML-DSA-65` | `live-pure-python-fips` | 1,952 | 3,309 | 5,261 | 39.706 | True |
| `ML-DSA-87` | `live-pure-python-fips` | 2,592 | 4,627 | 7,219 | 105.217 | True |
| `SLH-DSA-SHA2-128s` | `nist-spec-profile` | 32 | 7,856 | 7,888 | 20.400 | True |
| `HQC-128` | `nist-spec-profile` | 2,249 | 4,433 | 6,682 | 0.085 | True |
| `Indigenous-LWE-KEM-Demo` | `live-plugin` | 960 | 896 | 1,856 | 0.026 | True |

## 3. Tactical Simulation Observations

### Profile A: `Manpack VHF/UHF Mesh` (19,200 bps, MTU 256 B, Loss 8.0%, JamDuty 10.0%, 30 trials)
- `X25519`: 1 frame, `100.0%` survival, `340.9 ms` mean latency, `605.9 ms` group re-key convergence, MRS `84.1` (`Ready (Recommended)`)
- `Hybrid-X25519-ML-KEM-768`: 10 frames, `100.0%` survival, `3,447.1 ms` mean latency, `15,071.3 ms` re-key convergence, MRS `83.9` (`Ready (Recommended)`)
- `ML-KEM-768`: 10 frames, `100.0%` survival, `3,372.9 ms` mean latency, `15,149.8 ms` re-key convergence, MRS `81.6` (`Ready (Recommended)`)
- `Indigenous-LWE-KEM-Demo`: 8 frames, `90.0%` survival, `2,599.2 ms` mean latency, `14,014.7 ms` re-key convergence, MRS `79.1` (`Viable with MTU/Timer Tuning`)
- `ML-KEM-1024`: 14 frames, `93.3%` survival, `4,777.4 ms` mean latency, `21,679.4 ms` re-key convergence, MRS `74.2` (`Viable with MTU/Timer Tuning`)
- `ML-DSA-65`: 22 frames, `86.7%` survival, `8,286.4 ms` mean latency, `34,991.9 ms` re-key convergence, MRS `59.4` (`Constrained (High EW Risk)`)
- `SLH-DSA-SHA2-128s`: 33 frames, `86.7%` survival, `11,055.8 ms` mean latency, `55,938.9 ms` re-key convergence, MRS `55.3` (`Constrained (High EW Risk)`)

### Profile B: `High-Altitude Border SatCom` (512,000 bps, MTU 1,024 B, RTT 600 ms, Loss 5.0%, JamDuty 5.0%, 30 trials)
- `ML-KEM-1024`: 4 frames, `100.0%` survival, `3,297.9 ms` mean latency, `2,587.2 ms` re-key convergence, MRS `97.8` (`Ready (Recommended)`)
- `Hybrid-X25519-ML-KEM-768`: 3 frames, `100.0%` survival, `2,269.3 ms` mean latency, `3,136.1 ms` re-key convergence, MRS `97.3` (`Ready (Recommended)`)
- `ML-DSA-65`: 6 frames, `100.0%` survival, `5,186.2 ms` mean latency, `5,149.3 ms` re-key convergence, MRS `93.4` (`Ready (Recommended)`)

### 0%–40% Burst-Loss Collapse Sweep (`Manpack VHF/UHF Mesh`, JamDuty 10.0%, 25 trials)
- At `0.0%` loss: `X25519` (`100.0%`), `ML-KEM-768` (`100.0%`), `Hybrid-X25519-ML-KEM-768` (`100.0%`), `ML-DSA-65` (`100.0%`).
- At `40.0%` loss: `X25519` remains at `100.0%` survival (`557.9 ms`), `ML-KEM-768` and `Hybrid-X25519-ML-KEM-768` drop to `76.0%` survival (`5,957.7 ms` / `6,545.8 ms`), and `ML-DSA-65` (22 frames) collapses to **`40.0%` survival** (`13,002.5 ms`, MRS `38.8`).

*(Note: Individual sweep points with 25 trials exhibit normal Monte Carlo variance across correlated Gilbert-Elliott runs; increase `--trials` to 100+ for tighter confidence bands.)*
