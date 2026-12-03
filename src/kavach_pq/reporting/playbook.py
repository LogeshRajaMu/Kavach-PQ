"""Automated PQC Migration Playbook generator (Markdown + CSV)."""

from __future__ import annotations

import csv
from dataclasses import asdict
from datetime import datetime, timezone
import io

from kavach_pq.sim.engine import SimulationSummary
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.topologies.profiles import TacticalLinkProfile


def results_to_csv(summaries: list[SimulationSummary]) -> str:
    """Serialize simulation summaries to CSV without trial-level raw arrays."""
    if not summaries:
        return ""
    buf = io.StringIO()
    first = asdict(summaries[0])
    first.pop("trial_latencies_ms", None)
    fieldnames = list(first.keys())
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for s in summaries:
        row = asdict(s)
        row.pop("trial_latencies_ms", None)
        writer.writerow(row)
    return buf.getvalue()


def generate_migration_playbook_markdown(
    profile: TacticalLinkProfile,
    ew_config: EWChannelConfig,
    summaries: list[SimulationSummary],
) -> str:
    """Produce an actionable Markdown PQC Migration Playbook for a tactical link profile."""
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    ranked = sorted(summaries, key=lambda s: s.migration_readiness_score, reverse=True)
    pqc_candidates = [s for s in ranked if s.quantum_tier > 0]
    best_pqc = pqc_candidates[0] if pqc_candidates else (ranked[0] if ranked else None)

    lines = [
        f"# Kavach-PQ Migration Playbook: {profile.name}",
        "",
        f"- **Generated:** {ts}",
        f"- **Tactical Profile:** `{profile.key}` ({profile.description})",
        f"- **Link Envelope:** `{profile.bitrate_bps:,} bps` | MTU `{profile.mtu_bytes} B` (Effective payload `{profile.mtu_bytes - profile.frame_overhead_bytes} B`) | Nominal RTT `{profile.rtt_ms} ms` | Nodes `{profile.num_nodes}`",
        f"- **EW Stress Settings:** Mean burst loss `{ew_config.mean_loss_rate * 100:.1f}%`, Correlation `{ew_config.burst_correlation:.2f}`, Jamming duty cycle `{ew_config.jamming_duty_cycle * 100:.1f}%`",
        f"- **Target Processor Scaling:** `{ranked[0].cpu_target if ranked else profile.target_cpu_profile}`",
        "",
        "## 1. Comparative Simulation Summary",
        "",
        "| Algorithm | Mode | Wire (B) | Frames | Survival (%) | Mean Lat (ms) | Re-Key Conv (ms) | Airtime (%) | MRS (0-100) | Band |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ]

    for s in ranked:
        lines.append(
            f"| `{s.algorithm}` | `{s.execution_mode}` | {s.wire_bytes:,} | {s.fragments_per_handshake} | "
            f"{s.handshake_survival_rate * 100:.1f}% | {s.mean_handshake_latency_ms:,.1f} | "
            f"{s.rekey_convergence_ms:,.1f} | {s.airtime_utilization_pct:.2f}% | "
            f"**{s.migration_readiness_score:.1f}** | {s.readiness_band} |"
        )

    lines.extend(["", "## 2. Tactical Engineering Recommendations", ""])
    if best_pqc is not None:
        safe_rekey_s = max(60, int(round((best_pqc.rekey_convergence_ms / 1000.0) * 12)))
        lines.append(
            f"- **Top Quantum-Safe Candidate:** `{best_pqc.algorithm}` (MRS **{best_pqc.migration_readiness_score:.1f}/100**, `{best_pqc.readiness_band}`)."
        )
        if best_pqc.fragments_per_handshake > 6:
            lines.append(
                f"- **MTU & Framing Guidance:** `{best_pqc.algorithm}` splits across **{best_pqc.fragments_per_handshake} frames** at `{profile.mtu_bytes} B` MTU. "
                f"Consider link-layer forward error correction (FEC), raising frame size where RF hardware permits, or deploying **Hybrid X25519 + ML-KEM-768** on backhauls while keeping session keys cached longer on narrowband hops."
            )
        else:
            lines.append(
                f"- **MTU & Framing Guidance:** `{best_pqc.algorithm}` requires `{best_pqc.fragments_per_handshake}` frame(s) at `{profile.mtu_bytes} B` MTU, staying within manageable retransmission risk."
            )
        lines.append(
            f"- **Safe Group Re-Keying Interval:** Set routine re-keying >= `{safe_rekey_s} s` (keeping control-plane airtime overhead <= 8% under `{best_pqc.rekey_convergence_ms:,.0f} ms` convergence latency)."
        )
    lines.extend([
        "- **Calibration Notice (TRL-3):** Parameter bounds represent baseline open-literature envelopes and software timing models; calibrate CPU scaling factors and Markov burst parameters against Service SDR logs in Phase 1/5.",
        "",
    ])
    return "\n".join(lines)
