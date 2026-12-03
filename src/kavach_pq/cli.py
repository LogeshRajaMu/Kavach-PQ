"""Command-line interface for Kavach-PQ TRL-3 benchmarking and tactical PQC simulation."""

from __future__ import annotations

import argparse
from pathlib import Path

from kavach_pq import __trl__, __version__
from kavach_pq.crypto import get_provider, list_algorithms, load_custom_provider_from_file, oqs_available
from kavach_pq.reporting.playbook import generate_migration_playbook_markdown, results_to_csv
from kavach_pq.sim.engine import SimulationConfig, run_tactical_simulation
from kavach_pq.sim.ew_channel import EWChannelConfig
from kavach_pq.sim.metrics import compare_algorithms, run_loss_sensitivity_sweep
from kavach_pq.topologies.profiles import TACTICAL_PROFILES, get_profile


DEFAULT_COMPARE = [
    "X25519",
    "Ed25519",
    "RSA-2048",
    "ML-KEM-768",
    "Hybrid-X25519-ML-KEM-768",
    "ML-KEM-1024",
    "ML-DSA-65",
    "SLH-DSA-SHA2-128s",
]


def _cmd_benchmark(args: argparse.Namespace) -> int:
    algs = args.algorithms or list_algorithms()
    print(f"Kavach-PQ v{__version__} ({__trl__}) | liboqs native active: {oqs_available()}")
    print(f"{'Algorithm':<26} {'Mode':<22} {'PK (B)':>8} {'CT/Sig (B)':>10} {'Total (B)':>10} {'Total (ms)':>10} {'OK':>5}")
    print("-" * 98)
    for name in algs:
        res = get_provider(name).measure()
        print(
            f"{res.algorithm:<26} {res.execution_mode:<22} {res.public_key_bytes:>8,} "
            f"{res.payload_bytes:>10,} {res.total_wire_bytes:>10,} {res.total_compute_ms:>10.3f} {str(res.verified_roundtrip):>5}"
        )
    if args.plugin:
        p = load_custom_provider_from_file(args.plugin)
        res = p.measure()
        print(
            f"{res.algorithm:<26} {res.execution_mode:<22} {res.public_key_bytes:>8,} "
            f"{res.payload_bytes:>10,} {res.total_wire_bytes:>10,} {res.total_compute_ms:>10.3f} {str(res.verified_roundtrip):>5}"
        )
    return 0


def _cmd_simulate(args: argparse.Namespace) -> int:
    profile = get_profile(args.profile)
    ew = EWChannelConfig(
        mean_loss_rate=args.loss,
        burst_correlation=args.burst_corr,
        jamming_duty_cycle=args.jam_duty,
    )
    cfg = SimulationConfig(
        num_trials=args.trials,
        seed=args.seed,
        ew_config=ew,
        cpu_target=args.cpu_target,
        revoked_nodes=args.revoked_nodes,
    )
    algs = args.algorithms or DEFAULT_COMPARE
    summaries = compare_algorithms(profile, algs, sim_config=cfg)

    if args.plugin:
        plug = load_custom_provider_from_file(args.plugin)
        summaries.append(run_tactical_simulation(profile, plug, sim_config=cfg))
        summaries.sort(key=lambda s: s.migration_readiness_score, reverse=True)

    print(f"\nProfile: {profile.name} | {profile.bitrate_bps:,} bps | MTU={profile.mtu_bytes} B | Loss={args.loss*100:.1f}% | JamDuty={args.jam_duty*100:.1f}%")
    print(f"{'Algorithm':<26} {'Wire(B)':>8} {'Frames':>7} {'Surv%':>7} {'Mean(ms)':>10} {'ReKey(ms)':>11} {'MRS':>7}  {'Band'}")
    print("-" * 110)
    for s in summaries:
        print(
            f"{s.algorithm:<26} {s.wire_bytes:>8,} {s.fragments_per_handshake:>7} "
            f"{s.handshake_survival_rate*100:>6.1f}% {s.mean_handshake_latency_ms:>10,.1f} "
            f"{s.rekey_convergence_ms:>11,.1f} {s.migration_readiness_score:>7.1f}  {s.readiness_band}"
        )
    return 0


def _cmd_sweep(args: argparse.Namespace) -> int:
    profile = get_profile(args.profile)
    algs = args.algorithms or ["X25519", "ML-KEM-768", "Hybrid-X25519-ML-KEM-768", "ML-DSA-65"]
    rows = run_loss_sensitivity_sweep(
        profile=profile,
        algorithms=algs,
        loss_rates=[0.0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.40],
        jamming_duty_cycle=args.jam_duty,
        num_trials=args.trials,
        seed=args.seed,
    )
    print(f"\nLoss Sensitivity Sweep: {profile.name} (JamDuty={args.jam_duty*100:.1f}%)")
    print(f"{'Loss%':>6} {'Algorithm':<26} {'Frames':>7} {'Survival%':>10} {'MeanLat(ms)':>12} {'MRS':>7}")
    print("-" * 74)
    for r in rows:
        print(
            f"{r['loss_rate_pct']:>5.1f}% {str(r['algorithm']):<26} {int(r['fragments_per_handshake']):>7} "
            f"{float(r['handshake_survival_rate'])*100:>9.1f}% {float(r['mean_handshake_latency_ms']):>12,.1f} "
            f"{float(r['migration_readiness_score']):>7.1f}"
        )
    return 0


def _cmd_playbook(args: argparse.Namespace) -> int:
    profile = get_profile(args.profile)
    ew = EWChannelConfig(
        mean_loss_rate=args.loss,
        burst_correlation=args.burst_corr,
        jamming_duty_cycle=args.jam_duty,
    )
    cfg = SimulationConfig(num_trials=args.trials, seed=args.seed, ew_config=ew, cpu_target=args.cpu_target)
    algs = args.algorithms or DEFAULT_COMPARE
    summaries = compare_algorithms(profile, algs, sim_config=cfg)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"playbook_{profile.key}.md"
    csv_path = out_dir / f"metrics_{profile.key}.csv"

    md_path.write_text(generate_migration_playbook_markdown(profile, ew, summaries), encoding="utf-8")
    csv_path.write_text(results_to_csv(summaries), encoding="utf-8")
    print(f"Wrote playbook: {md_path}")
    print(f"Wrote metrics:  {csv_path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kavach-pq",
        description="Kavach-PQ (TRL-3): Quantum-Safe Key Management & Tactical Network Migration Simulator",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_bench = sub.add_parser("benchmark", help="Benchmark cryptographic primitives and wire sizes")
    p_bench.add_argument("--algorithms", nargs="+", help="Subset of algorithm identifiers")
    p_bench.add_argument("--plugin", help="Optional path to local custom cipher plugin .py file")
    p_bench.set_defaults(func=_cmd_benchmark)

    for cmd_name, help_txt, fn in [
        ("simulate", "Simulate PQC key exchange across a tactical profile", _cmd_simulate),
        ("playbook", "Generate Markdown and CSV PQC migration playbook", _cmd_playbook),
    ]:
        p = sub.add_parser(cmd_name, help=help_txt)
        p.add_argument("--profile", default="manpack_vhf_uhf", choices=sorted(TACTICAL_PROFILES.keys()))
        p.add_argument("--algorithms", nargs="+", help="Algorithms to evaluate")
        p.add_argument("--loss", type=float, default=0.05, help="Mean burst packet loss (0.0-0.5)")
        p.add_argument("--burst-corr", type=float, default=0.70, help="Gilbert-Elliott burst correlation (0.0-0.95)")
        p.add_argument("--jam-duty", type=float, default=0.10, help="Periodic RF jamming duty cycle (0.0-0.8)")
        p.add_argument("--trials", type=int, default=30, help="Monte Carlo trials per algorithm")
        p.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
        p.add_argument("--cpu-target", help="Target processor scaling (host_x86, arm_cortex_a53, arm_cortex_m4, fpga_softcore)")
        p.add_argument("--revoked-nodes", type=int, default=1, help="Nodes revoked during emergency re-key")
        if cmd_name == "simulate":
            p.add_argument("--plugin", help="Optional local custom cipher plugin .py file")
        else:
            p.add_argument("--out-dir", default="outputs", help="Directory for generated playbook files")
        p.set_defaults(func=fn)

    p_sweep = sub.add_parser("sweep", help="Run 0 to 40 percent packet-loss sensitivity sweep")
    p_sweep.add_argument("--profile", default="manpack_vhf_uhf", choices=sorted(TACTICAL_PROFILES.keys()))
    p_sweep.add_argument("--algorithms", nargs="+", help="Algorithms to sweep")
    p_sweep.add_argument("--jam-duty", type=float, default=0.0, help="Periodic RF jamming duty cycle")
    p_sweep.add_argument("--trials", type=int, default=25, help="Trials per loss point")
    p_sweep.add_argument("--seed", type=int, default=42, help="Random seed")
    p_sweep.set_defaults(func=_cmd_sweep)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
