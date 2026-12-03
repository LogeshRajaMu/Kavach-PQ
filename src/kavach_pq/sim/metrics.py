"""Comparative scenario runners and burst-loss sensitivity sweeps for handshake-collapse detection."""

from __future__ import annotations

from dataclasses import asdict
from typing import Iterable

from kavach_pq.crypto.providers import get_provider
from kavach_pq.sim.engine import SimulationConfig, SimulationSummary, run_tactical_simulation
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.topologies.profiles import TacticalLinkProfile


def compare_algorithms(
    profile: TacticalLinkProfile,
    algorithms: Iterable[str],
    sim_config: SimulationConfig | None = None,
) -> list[SimulationSummary]:
    """Run identical Monte Carlo trials across a list of algorithms and rank by Readiness Score."""
    cfg = sim_config or SimulationConfig()
    results: list[SimulationSummary] = []
    for alg_name in algorithms:
        provider = get_provider(alg_name)
        measured = provider.measure()
        summary = run_tactical_simulation(
            profile=profile,
            provider=provider,
            sim_config=cfg,
            measured_primary=measured,
        )
        results.append(summary)
    return sorted(results, key=lambda r: r.migration_readiness_score, reverse=True)


def run_loss_sensitivity_sweep(
    profile: TacticalLinkProfile,
    algorithms: Iterable[str],
    loss_rates: Iterable[float] = (0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40),
    jamming_duty_cycle: float = 0.0,
    num_trials: int = 25,
    seed: int = 42,
) -> list[dict[str, object]]:
    """Sweep packet loss from 0% to 40% to locate handshake-collapse thresholds per algorithm."""
    rows: list[dict[str, object]] = []
    alg_list = list(algorithms)
    cached_measurements = {}
    cached_providers = {}
    for alg_name in alg_list:
        p = get_provider(alg_name)
        cached_providers[alg_name] = p
        cached_measurements[alg_name] = p.measure()

    for loss in loss_rates:
        ew = EWChannelConfig(
            mean_loss_rate=float(loss),
            burst_correlation=0.70,
            jamming_duty_cycle=jamming_duty_cycle,
        )
        cfg = SimulationConfig(num_trials=num_trials, seed=seed, ew_config=ew)
        for alg_name in alg_list:
            s = run_tactical_simulation(
                profile=profile,
                provider=cached_providers[alg_name],
                sim_config=cfg,
                measured_primary=cached_measurements[alg_name],
            )
            row = asdict(s)
            row["loss_rate_pct"] = round(float(loss) * 100.0, 1)
            row.pop("trial_latencies_ms", None)
            rows.append(row)
    return rows
