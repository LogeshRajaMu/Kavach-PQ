"""Tests for SimPy discrete-event tactical network simulation engine."""

from kavach_pq.crypto import get_provider
from kavach_pq.sim.engine import SimulationConfig, run_tactical_simulation
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.topologies.profiles import get_profile


def test_mtu_fragmentation_and_latency_growth() -> None:
    profile = get_profile("manpack_vhf_uhf")
    cfg = SimulationConfig(
        num_trials=20,
        seed=42,
        ew_config=EWChannelConfig(mean_loss_rate=0.02, jamming_duty_cycle=0.0),
    )
    x_res = run_tactical_simulation(profile, get_provider("X25519"), cfg)
    pq_res = run_tactical_simulation(profile, get_provider("ML-KEM-768"), cfg)

    assert x_res.fragments_per_handshake == 1
    assert pq_res.fragments_per_handshake == 10
    assert pq_res.mean_handshake_latency_ms > x_res.mean_handshake_latency_ms
    assert pq_res.rekey_convergence_ms > x_res.rekey_convergence_ms


def test_heavy_ew_degrades_large_pqc_more_than_ecc() -> None:
    profile = get_profile("manpack_vhf_uhf")
    heavy_ew = EWChannelConfig(mean_loss_rate=0.35, burst_correlation=0.75, jamming_duty_cycle=0.30)
    cfg = SimulationConfig(num_trials=30, seed=7, ew_config=heavy_ew)

    ecc = run_tactical_simulation(profile, get_provider("X25519"), cfg)
    slh = run_tactical_simulation(profile, get_provider("SLH-DSA-SHA2-128s"), cfg)
    assert ecc.handshake_survival_rate >= slh.handshake_survival_rate
    assert slh.fragments_per_handshake > 20
