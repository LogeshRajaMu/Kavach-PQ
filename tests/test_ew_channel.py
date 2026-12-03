"""Tests for Gilbert-Elliott burst packet-loss and periodic RF jamming channel model."""

import random

from kavach_pq.sim.ew_channel import EWChannelConfig, GilbertElliottChannel


def test_channel_deterministic_with_seed() -> None:
    cfg = EWChannelConfig(mean_loss_rate=0.15, burst_correlation=0.75, jamming_duty_cycle=0.20)
    c1 = GilbertElliottChannel(cfg, random.Random(123))
    c2 = GilbertElliottChannel(cfg, random.Random(123))
    seq1 = [c1.step_packet_dropped(i * 100.0) for i in range(100)]
    seq2 = [c2.step_packet_dropped(i * 100.0) for i in range(100)]
    assert seq1 == seq2


def test_zero_loss_without_jamming_drops_nothing() -> None:
    cfg = EWChannelConfig(mean_loss_rate=0.0, burst_correlation=0.0, jamming_duty_cycle=0.0)
    ch = GilbertElliottChannel(cfg, random.Random(9))
    drops = sum(1 for i in range(200) if ch.step_packet_dropped(i * 50.0)[0])
    assert drops == 0


def test_jamming_duty_cycle_activates_periodically() -> None:
    cfg = EWChannelConfig(mean_loss_rate=0.0, jamming_duty_cycle=0.25, jamming_period_ms=1000.0)
    ch = GilbertElliottChannel(cfg, random.Random(1))
    assert ch.is_jammed(100.0) is True
    assert ch.is_jammed(500.0) is False
