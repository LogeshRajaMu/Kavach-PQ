"""Electronic Warfare (EW) contested channel model using Gilbert-Elliott bursts and jamming duty cycles."""

from __future__ import annotations

from dataclasses import dataclass
import random


@dataclass(frozen=True)
class EWChannelConfig:
    """Parameterized contested RF impairment configuration."""

    mean_loss_rate: float = 0.05  # Target overall packet drop rate outside active jam pulse (0.0 - 0.5)
    burst_correlation: float = 0.70  # Tendency to stay in BAD burst state (p_bb)
    jamming_duty_cycle: float = 0.0  # Fraction of time periodic jammer is active (0.0 - 0.8)
    jamming_period_ms: float = 2000.0
    jamming_drop_prob: float = 0.85  # Drop probability while jammer pulse is ON

    def validate(self) -> None:
        if not (0.0 <= self.mean_loss_rate <= 0.95):
            raise ValueError("mean_loss_rate must be between 0.0 and 0.95")
        if not (0.0 <= self.burst_correlation < 0.99):
            raise ValueError("burst_correlation must be in [0.0, 0.99)")
        if not (0.0 <= self.jamming_duty_cycle <= 0.95):
            raise ValueError("jamming_duty_cycle must be between 0.0 and 0.95")


class GilbertElliottChannel:
    """Two-state Markov burst packet-loss channel overlaid with periodic RF jamming pulses.

    States:
      - GOOD (0): low background loss (p_loss_good)
      - BAD  (1): high burst loss (p_loss_bad)

    Transition probabilities are derived cleanly from target steady-state loss rate
    and burst correlation factor so users can sweep loss from 0% to 40%+ deterministically.
    """

    def __init__(self, config: EWChannelConfig, rng: random.Random) -> None:
        config.validate()
        self.config = config
        self.rng = rng
        self.in_bad_state = False

        p_loss_good = min(0.01, config.mean_loss_rate * 0.15)
        p_loss_bad = 0.80

        if config.mean_loss_rate <= p_loss_good:
            self.p_g_to_b = 0.0
            self.p_b_to_g = 1.0
            self.p_loss_good = config.mean_loss_rate
            self.p_loss_bad = config.mean_loss_rate
        else:
            # Stationary BAD probability pi_B solving pi_B * p_bad + (1 - pi_B) * p_good = mean_loss_rate
            pi_b = min(0.95, max(0.0, (config.mean_loss_rate - p_loss_good) / (p_loss_bad - p_loss_good)))
            self.p_b_to_g = max(0.02, 1.0 - config.burst_correlation)
            self.p_g_to_b = min(0.95, (pi_b * self.p_b_to_g) / max(1e-6, 1.0 - pi_b))
            self.p_loss_good = p_loss_good
            self.p_loss_bad = p_loss_bad

    def is_jammed(self, sim_time_ms: float) -> bool:
        if self.config.jamming_duty_cycle <= 0.0 or self.config.jamming_period_ms <= 0.0:
            return False
        phase = (sim_time_ms % self.config.jamming_period_ms) / self.config.jamming_period_ms
        return phase < self.config.jamming_duty_cycle

    def step_packet_dropped(self, sim_time_ms: float) -> tuple[bool, bool]:
        """Advance channel Markov state by one frame and return (dropped, jammer_active)."""
        if self.in_bad_state:
            if self.rng.random() < self.p_b_to_g:
                self.in_bad_state = False
        else:
            if self.rng.random() < self.p_g_to_b:
                self.in_bad_state = True

        jammer_active = self.is_jammed(sim_time_ms)
        if jammer_active and self.rng.random() < self.config.jamming_drop_prob:
            return True, True

        p_drop = self.p_loss_bad if self.in_bad_state else self.p_loss_good
        return (self.rng.random() < p_drop), jammer_active
