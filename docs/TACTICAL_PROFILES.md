# Defence Tactical Link Profiles (TRL-3 Calibration Baseline)

The four built-in profiles in `src/kavach_pq/topologies/profiles.py` encode representative operational parameter envelopes derived from open military communications literature. During Phase 1 (Months 1–3) of the iDEX roadmap, these baseline profiles are calibrated directly against unclassified/sanitized parameters supplied by Service Nodal Officers.

| Profile Key | Tactical Network | Default Bitrate | Envelope Range | Frame / MTU | Nominal RTT | Nodes | Topology | Target CPU Preset |
| :--- | :--- | ---: | :--- | ---: | ---: | ---: | :--- | :--- |
| `manpack_vhf_uhf` | Manpack VHF/UHF Mesh | 19.2 kbps | 9.6–64 kbps | 256 B | 80 ms | 12 | Multi-hop Mesh | `arm_cortex_m4` |
| `border_satcom` | High-Altitude Border SatCom | 512 kbps | 256 kbps–2 Mbps | 1,024 B | 600 ms | 6 | Star Relay | `arm_cortex_a53` |
| `uav_swarm_c2` | UAV Swarm C2 Relay | 256 kbps | 100 kbps–1 Mbps | 512 B | 45 ms | 16 | Hierarchical Swarm Tree | `arm_cortex_a53` |
| `naval_los` | Naval Line-of-Sight Link | 1,024 kbps | 512 kbps–4 Mbps | 1,500 B | 20 ms | 10 | Ring Mesh | `fpga_softcore` |

## Key Migration Phenomena Modeled

1. **VHF/UHF Fragmentation Amplification:** At `256 B` MTU (`240 B` effective payload after 16 B framing), `ML-KEM-768` splits into **10 frames** and `ML-DSA-65` splits into **22 frames**. Under `8%–40%` burst loss, multi-frame ARQ retries cause non-linear completion collapse.
2. **SatCom High-RTT Handshake Delays:** Even at `512 kbps`, a `600 ms` round-trip time makes multi-hop retries and large key-rotation sequences noticeably expensive if frame loss triggers timeouts.
3. **UAV Swarm Churn & Emergency Revocation:** Compromised-node revocation triggers immediate re-keying across all remaining active swarm nodes serialized through the ground control / relay radio channel.
4. **Naval LOS Bandwidth Trade-Offs:** Higher data rates and `1,500 B` MTUs handle `Hybrid X25519 + ML-KEM-768` cleanly while surfacing signature overhead differences (`ML-DSA-65` vs. `SLH-DSA`).
