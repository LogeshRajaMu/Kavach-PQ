"""SimPy discrete-event network simulation kernel for tactical PQC key-management evaluation."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
import statistics
import networkx as nx
import simpy

from kavach_pq.crypto.base import CryptoBenchmarkResult, CryptoProvider
from kavach_pq.sim.ew_channel import EWChannelConfig, GilbertElliottChannel
from kavach_pq.topologies.profiles import TacticalLinkProfile, build_tactical_graph


# Illustrative hardware-normalized CPU scaling multipliers relative to host x86_64
# Intended for Phase-1 / Phase-5 calibration against Service SDR timing traces.
CPU_SCALE_FACTORS: dict[str, float] = {
    "host_x86": 1.0,
    "arm_cortex_a53": 4.5,
    "fpga_softcore": 9.0,
    "arm_cortex_m4": 28.0,
}


@dataclass(frozen=True)
class SimulationConfig:
    """Configuration for a Monte Carlo tactical discrete-event run."""

    num_trials: int = 30
    seed: int = 42
    ew_config: EWChannelConfig = field(default_factory=EWChannelConfig)
    cpu_target: str | None = None  # Defaults to profile.target_cpu_profile
    revoked_nodes: int = 1  # Emergency revocation triggers group re-key across remaining nodes
    rekey_interval_s: float | None = None  # Defaults to profile.default_rekey_interval_s


@dataclass(frozen=True)
class SimulationSummary:
    """Aggregated empirical simulation metrics for a cipher/profile pair."""

    algorithm: str
    auth_algorithm: str | None
    profile_key: str
    profile_name: str
    cpu_target: str
    execution_mode: str
    wire_bytes: int
    effective_mtu_payload_bytes: int
    fragments_per_handshake: int
    avg_hops: float
    num_trials: int
    successful_trials: int
    handshake_survival_rate: float
    mean_handshake_latency_ms: float
    p95_handshake_latency_ms: float
    max_handshake_latency_ms: float
    rekey_convergence_ms: float
    airtime_utilization_pct: float
    retransmission_rate: float
    scaled_cpu_compute_ms: float
    quantum_tier: int
    migration_readiness_score: float = 0.0
    readiness_band: str = ""
    trial_latencies_ms: list[float] = field(default_factory=list)


def _compute_mrs(
    survival_rate: float,
    rekey_convergence_ms: float,
    airtime_utilization_pct: float,
    quantum_tier: int,
    rekey_interval_s: float,
) -> tuple[float, str]:
    """Compute transparent 0-100 Migration Readiness Score matching Annexure-2 weights:
    40% Handshake survival under EW + 25% Re-key convergence + 20% Airtime efficiency + 15% Quantum security tier.
    """
    survival_component = max(0.0, min(1.0, survival_rate)) * 40.0

    # Target: complete full group re-key within <= 10% of re-key interval (or <= 15s cap for fast tactical nets)
    budget_ms = min(15_000.0, max(2_000.0, rekey_interval_s * 100.0))
    rekey_ratio = max(0.0, min(1.0, 1.0 - (rekey_convergence_ms / (budget_ms * 2.0))))
    if survival_rate <= 0.05:
        rekey_ratio = 0.0
    rekey_component = rekey_ratio * 25.0

    # Airtime utilization penalty: penalize strongly if control/re-key airtime eats > 25% of channel duty
    airtime_score = max(0.0, min(1.0, 1.0 - (airtime_utilization_pct / 35.0)))
    airtime_component = airtime_score * 20.0

    # Security tier: 0 (classical)=0, 1=0.55, 2=0.70, 3=0.85, 4(hybrid L3)=1.0, 5=1.0
    tier_map = {0: 0.0, 1: 0.55, 2: 0.70, 3: 0.85, 4: 1.0, 5: 1.0}
    security_component = tier_map.get(quantum_tier, 0.75) * 15.0

    score = round(survival_component + rekey_component + airtime_component + security_component, 2)
    if score >= 80.0:
        band = "Ready (Recommended)"
    elif score >= 60.0:
        band = "Viable with MTU/Timer Tuning"
    elif score >= 40.0:
        band = "Constrained (High EW Risk)"
    else:
        band = "Unsuitable (Handshake Collapse Risk)"
    return score, band


def run_tactical_simulation(
    profile: TacticalLinkProfile,
    provider: CryptoProvider,
    sim_config: SimulationConfig | None = None,
    auth_provider: CryptoProvider | None = None,
    measured_primary: CryptoBenchmarkResult | None = None,
    measured_auth: CryptoBenchmarkResult | None = None,
) -> SimulationSummary:
    """Execute a seeded SimPy discrete-event Monte Carlo simulation for a tactical profile."""
    cfg = sim_config or SimulationConfig()
    cfg.ew_config.validate()

    cpu_target = cfg.cpu_target or profile.target_cpu_profile
    if cpu_target not in CPU_SCALE_FACTORS:
        raise ValueError(f"Unknown cpu_target '{cpu_target}'. Valid: {', '.join(CPU_SCALE_FACTORS.keys())}")
    cpu_scale = CPU_SCALE_FACTORS[cpu_target]

    m1 = measured_primary or provider.measure()
    m2 = (measured_auth or auth_provider.measure()) if auth_provider is not None else None

    wire_bytes = m1.total_wire_bytes + (m2.total_wire_bytes if m2 else 0)
    base_compute_ms = m1.total_compute_ms + (m2.total_compute_ms if m2 else 0)
    scaled_compute_ms = base_compute_ms * cpu_scale

    eff_payload = max(16, profile.mtu_bytes - profile.frame_overhead_bytes)
    fragments = max(1, math.ceil(wire_bytes / eff_payload))

    graph = build_tactical_graph(profile, seed=cfg.seed)
    member_nodes = [n for n in graph.nodes() if n != 0]
    rng = random.Random(cfg.seed)
    channel = GilbertElliottChannel(cfg.ew_config, rng)

    hop_counts: list[int] = []
    trial_latencies: list[float] = []
    total_frames_sent = 0
    total_retransmissions = 0
    successful_trials = 0

    def transmit_frame(
        env: simpy.Environment,
        tx_res: simpy.Resource | None,
        frame_bytes: int,
    ) -> simpy.events.Event:  # type: ignore[type-arg]
        nonlocal total_frames_sent, total_retransmissions
        wire_frame_bytes = frame_bytes + profile.frame_overhead_bytes
        tx_ms = (wire_frame_bytes * 8.0 / profile.bitrate_bps) * 1000.0
        prop_ms = profile.rtt_ms / 2.0

        for attempt in range(profile.max_arq_retries + 1):
            total_frames_sent += 1
            if tx_res is not None:
                with tx_res.request() as req:
                    yield req
                    yield env.timeout(tx_ms)
            else:
                yield env.timeout(tx_ms)

            yield env.timeout(prop_ms)
            dropped, _ = channel.step_packet_dropped(env.now)
            if not dropped:
                return True
            if attempt < profile.max_arq_retries:
                total_retransmissions += 1
                yield env.timeout(profile.arq_ack_timeout_ms)
        return False

    def run_single_handshake(dst_node: int, jitter_ms: float) -> tuple[bool, float, int]:
        path = nx.shortest_path(graph, source=0, target=dst_node)
        hops = max(1, len(path) - 1)
        env = simpy.Environment(initial_time=jitter_ms)
        outcome = {"ok": False, "latency_ms": 0.0}

        def proc() -> simpy.events.Event:  # type: ignore[type-arg]
            t_start = env.now
            yield env.timeout(scaled_compute_ms)

            remaining = wire_bytes
            for _ in range(hops):
                rem_hop = remaining
                for _frag_idx in range(fragments):
                    chunk = min(eff_payload, rem_hop)
                    rem_hop -= chunk
                    ok = yield env.process(transmit_frame(env, None, chunk))
                    if not ok:
                        outcome["ok"] = False
                        outcome["latency_ms"] = env.now - t_start
                        return
            outcome["ok"] = True
            outcome["latency_ms"] = env.now - t_start

        env.process(proc())
        env.run()
        return outcome["ok"], float(outcome["latency_ms"]), hops

    for t_idx in range(max(1, cfg.num_trials)):
        dst = member_nodes[t_idx % len(member_nodes)]
        jitter = rng.uniform(0.0, cfg.ew_config.jamming_period_ms)
        ok, lat_ms, hops = run_single_handshake(dst, jitter)
        hop_counts.append(hops)
        if ok:
            successful_trials += 1
            trial_latencies.append(lat_ms)

    # Simulate concurrent group re-keying cascade across remaining non-revoked nodes
    active_targets = member_nodes[: max(1, len(member_nodes) - max(0, cfg.revoked_nodes))]
    rekey_env = simpy.Environment()
    cmd_radio_tx = simpy.Resource(rekey_env, capacity=1)
    rekey_finish_times: list[float] = []

    def rekey_member(dst_node: int) -> simpy.events.Event:  # type: ignore[type-arg]
        path = nx.shortest_path(graph, source=0, target=dst_node)
        hops = max(1, len(path) - 1)
        yield rekey_env.timeout(scaled_compute_ms * 0.5)
        for hop_idx in range(hops):
            rem = wire_bytes
            res = cmd_radio_tx if hop_idx == 0 else None
            for _ in range(fragments):
                chunk = min(eff_payload, rem)
                rem -= chunk
                ok = yield rekey_env.process(transmit_frame(rekey_env, res, chunk))
                if not ok:
                    return
        rekey_finish_times.append(rekey_env.now)

    for node in active_targets:
        rekey_env.process(rekey_member(node))
    rekey_env.run()

    rekey_conv_ms = max(rekey_finish_times) if rekey_finish_times else (
        (fragments * (profile.mtu_bytes * 8.0 / profile.bitrate_bps) * 1000.0) * len(active_targets) * (profile.max_arq_retries + 1)
    )

    rekey_interval_s = cfg.rekey_interval_s or profile.default_rekey_interval_s
    airtime_ms_per_epoch = (
        len(active_targets)
        * (sum(hop_counts) / max(1, len(hop_counts)))
        * fragments
        * ((profile.mtu_bytes * 8.0 / profile.bitrate_bps) * 1000.0)
        * (1.0 + (total_retransmissions / max(1, total_frames_sent)))
    )
    airtime_pct = min(100.0, (airtime_ms_per_epoch / (rekey_interval_s * 1000.0)) * 100.0)

    survival_rate = successful_trials / max(1, cfg.num_trials)
    mean_lat = statistics.mean(trial_latencies) if trial_latencies else 0.0
    if trial_latencies:
        sorted_lats = sorted(trial_latencies)
        p95_idx = min(len(sorted_lats) - 1, int(math.ceil(0.95 * len(sorted_lats))) - 1)
        p95_lat = sorted_lats[p95_idx]
        max_lat = sorted_lats[-1]
    else:
        p95_lat = 0.0
        max_lat = 0.0

    effective_q_tier = min(
        provider.spec.quantum_tier,
        auth_provider.spec.quantum_tier if auth_provider is not None else provider.spec.quantum_tier,
    )
    mrs, band = _compute_mrs(
        survival_rate=survival_rate,
        rekey_convergence_ms=rekey_conv_ms,
        airtime_utilization_pct=airtime_pct,
        quantum_tier=effective_q_tier,
        rekey_interval_s=rekey_interval_s,
    )

    exec_mode = m1.execution_mode
    if m2 is not None and m2.execution_mode != m1.execution_mode:
        exec_mode = f"{m1.execution_mode}+{m2.execution_mode}"

    return SimulationSummary(
        algorithm=provider.spec.name,
        auth_algorithm=auth_provider.spec.name if auth_provider else None,
        profile_key=profile.key,
        profile_name=profile.name,
        cpu_target=cpu_target,
        execution_mode=exec_mode,
        wire_bytes=wire_bytes,
        effective_mtu_payload_bytes=eff_payload,
        fragments_per_handshake=fragments,
        avg_hops=round(sum(hop_counts) / max(1, len(hop_counts)), 2),
        num_trials=cfg.num_trials,
        successful_trials=successful_trials,
        handshake_survival_rate=round(survival_rate, 4),
        mean_handshake_latency_ms=round(mean_lat, 2),
        p95_handshake_latency_ms=round(p95_lat, 2),
        max_handshake_latency_ms=round(max_lat, 2),
        rekey_convergence_ms=round(rekey_conv_ms, 2),
        airtime_utilization_pct=round(airtime_pct, 3),
        retransmission_rate=round(total_retransmissions / max(1, total_frames_sent), 4),
        scaled_cpu_compute_ms=round(scaled_compute_ms, 3),
        quantum_tier=effective_q_tier,
        migration_readiness_score=mrs,
        readiness_band=band,
        trial_latencies_ms=[round(v, 2) for v in trial_latencies],
    )
