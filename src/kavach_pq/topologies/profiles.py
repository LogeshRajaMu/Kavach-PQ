"""Pre-configured defence tactical link profiles and NetworkX topology builders."""

from __future__ import annotations

from dataclasses import dataclass
import networkx as nx


@dataclass(frozen=True)
class TacticalLinkProfile:
    """Operational RF, MTU, latency, and topology envelope for a tactical link class."""

    key: str
    name: str
    description: str
    bitrate_bps: int
    mtu_bytes: int
    frame_overhead_bytes: int
    rtt_ms: float
    num_nodes: int
    topology_kind: str  # "mesh", "star_relay", "swarm_tree", "ring_mesh"
    default_rekey_interval_s: float
    max_arq_retries: int
    arq_ack_timeout_ms: float
    target_cpu_profile: str  # "arm_cortex_m4", "arm_cortex_a53", "fpga_softcore", "host_x86"
    calibration_note: str


TACTICAL_PROFILES: dict[str, TacticalLinkProfile] = {
    "manpack_vhf_uhf": TacticalLinkProfile(
        key="manpack_vhf_uhf",
        name="Manpack VHF/UHF Mesh",
        description="Multi-hop platoon combat net radio mesh (9.6-64 kbps, 128-256 B frames).",
        bitrate_bps=19_200,
        mtu_bytes=256,
        frame_overhead_bytes=16,
        rtt_ms=80.0,
        num_nodes=12,
        topology_kind="mesh",
        default_rekey_interval_s=300.0,
        max_arq_retries=5,
        arq_ack_timeout_ms=220.0,
        target_cpu_profile="arm_cortex_m4",
        calibration_note="Baseline envelope (9.6-64 kbps, 128-256 B MTU) for Phase-1 Service calibration.",
    ),
    "border_satcom": TacticalLinkProfile(
        key="border_satcom",
        name="High-Altitude Border SatCom",
        description="GEO/HEO tactical backhaul link (256 kbps-2 Mbps, 500-700 ms RTT).",
        bitrate_bps=512_000,
        mtu_bytes=1024,
        frame_overhead_bytes=24,
        rtt_ms=600.0,
        num_nodes=6,
        topology_kind="star_relay",
        default_rekey_interval_s=600.0,
        max_arq_retries=4,
        arq_ack_timeout_ms=900.0,
        target_cpu_profile="arm_cortex_a53",
        calibration_note="Baseline envelope (256 kbps-2 Mbps, 500-700 ms RTT) for Phase-1 Service calibration.",
    ),
    "uav_swarm_c2": TacticalLinkProfile(
        key="uav_swarm_c2",
        name="UAV Swarm C2 Relay",
        description="Dynamic multi-hop aerial command-and-control link (100 kbps-1 Mbps, 256-576 B MTU).",
        bitrate_bps=256_000,
        mtu_bytes=512,
        frame_overhead_bytes=20,
        rtt_ms=45.0,
        num_nodes=16,
        topology_kind="swarm_tree",
        default_rekey_interval_s=180.0,
        max_arq_retries=4,
        arq_ack_timeout_ms=140.0,
        target_cpu_profile="arm_cortex_a53",
        calibration_note="Baseline envelope (100 kbps-1 Mbps, 256-576 B MTU) for Phase-1 Service calibration.",
    ),
    "naval_los": TacticalLinkProfile(
        key="naval_los",
        name="Naval Line-of-Sight Link",
        description="Fleet maritime tactical coordination link (512 kbps-4 Mbps, 576-1,500 B MTU).",
        bitrate_bps=1_024_000,
        mtu_bytes=1500,
        frame_overhead_bytes=28,
        rtt_ms=20.0,
        num_nodes=10,
        topology_kind="ring_mesh",
        default_rekey_interval_s=900.0,
        max_arq_retries=4,
        arq_ack_timeout_ms=90.0,
        target_cpu_profile="fpga_softcore",
        calibration_note="Baseline envelope (512 kbps-4 Mbps, 576-1,500 B MTU) for Phase-1 Service calibration.",
    ),
}


def get_profile(key: str) -> TacticalLinkProfile:
    """Return a pre-configured tactical link profile by key."""
    if key not in TACTICAL_PROFILES:
        valid = ", ".join(sorted(TACTICAL_PROFILES.keys()))
        raise KeyError(f"Unknown tactical profile '{key}'. Valid options: {valid}")
    return TACTICAL_PROFILES[key]


def build_tactical_graph(profile: TacticalLinkProfile, seed: int = 42) -> nx.DiGraph:
    """Build a directed NetworkX topology graph representing the selected tactical profile."""
    g = nx.DiGraph()
    n = max(2, profile.num_nodes)

    for idx in range(n):
        role = "command_post" if idx == 0 else ("relay" if idx <= 2 and n >= 6 else "edge_node")
        g.add_node(idx, label=f"N{idx:02d}", role=role)

    def add_duplex(u: int, v: int, weight: float = 1.0) -> None:
        g.add_edge(u, v, weight=weight, bitrate_bps=profile.bitrate_bps)
        g.add_edge(v, u, weight=weight, bitrate_bps=profile.bitrate_bps)

    if profile.topology_kind == "star_relay":
        # Command node 0 connects through relay 1 to remote forward terminals
        add_duplex(0, 1)
        for idx in range(2, n):
            add_duplex(1, idx)
    elif profile.topology_kind == "swarm_tree":
        # Hierarchical aerial relay tree with peer cross-links
        for idx in range(1, n):
            parent = (idx - 1) // 2
            add_duplex(parent, idx)
        for idx in range(2, n - 1, 2):
            add_duplex(idx, idx + 1)
    elif profile.topology_kind == "ring_mesh":
        for idx in range(n):
            add_duplex(idx, (idx + 1) % n)
        for idx in range(0, n, 3):
            add_duplex(0, idx) if idx != 0 else None
    else:
        # Tactical manpack mesh: multi-hop Watts-Strogatz-style deterministic mesh
        base = nx.watts_strogatz_graph(n=n, k=min(4, max(2, n - 1)), p=0.25, seed=seed)
        if not nx.is_connected(base):
            for idx in range(1, n):
                base.add_edge(idx - 1, idx)
        for u, v in base.edges():
            add_duplex(int(u), int(v))

    return g
