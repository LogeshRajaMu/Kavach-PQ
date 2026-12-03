"""Tests for Migration Readiness Score, sensitivity sweeps, and playbook exports."""

from kavach_pq.reporting.playbook import generate_migration_playbook_markdown, results_to_csv
from kavach_pq.sim.engine import SimulationConfig
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.sim.metrics import compare_algorithms, run_loss_sensitivity_sweep
from kavach_pq.topologies.profiles import get_profile


def test_mrs_bounds_and_playbook_exports() -> None:
    profile = get_profile("uav_swarm_c2")
    ew = EWChannelConfig(mean_loss_rate=0.05, jamming_duty_cycle=0.10)
    cfg = SimulationConfig(num_trials=15, seed=11, ew_config=ew)
    summaries = compare_algorithms(profile, ["X25519", "ML-KEM-768", "Hybrid-X25519-ML-KEM-768"], cfg)

    assert len(summaries) == 3
    for s in summaries:
        assert 0.0 <= s.migration_readiness_score <= 100.0
        assert s.readiness_band != ""

    md = generate_migration_playbook_markdown(profile, ew, summaries)
    csv_txt = results_to_csv(summaries)
    assert "Kavach-PQ Migration Playbook" in md
    assert "Hybrid-X25519-ML-KEM-768" in md
    assert "migration_readiness_score" in csv_txt


def test_loss_sensitivity_sweep_covers_all_points() -> None:
    profile = get_profile("border_satcom")
    rows = run_loss_sensitivity_sweep(
        profile=profile,
        algorithms=["X25519", "ML-KEM-768"],
        loss_rates=[0.0, 0.20, 0.40],
        num_trials=10,
        seed=5,
    )
    assert len(rows) == 6
    loss_points = {r["loss_rate_pct"] for r in rows}
    assert loss_points == {0.0, 20.0, 40.0}
