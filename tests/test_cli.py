"""CLI smoke tests for Kavach-PQ subcommands."""

from pathlib import Path

from kavach_pq.cli import main


def test_cli_subcommands_run_cleanly(tmp_path: Path) -> None:
    assert main(["benchmark", "--algorithms", "X25519", "ML-KEM-768"]) == 0
    assert main(["simulate", "--profile", "manpack_vhf_uhf", "--algorithms", "X25519", "ML-KEM-768", "--trials", "5"]) == 0
    assert main(["sweep", "--profile", "manpack_vhf_uhf", "--algorithms", "X25519", "ML-KEM-768", "--trials", "5"]) == 0
    assert main(["playbook", "--profile", "uav_swarm_c2", "--algorithms", "X25519", "ML-KEM-768", "--trials", "5", "--out-dir", str(tmp_path)]) == 0
    assert (tmp_path / "playbook_uav_swarm_c2.md").is_file()
    assert (tmp_path / "metrics_uav_swarm_c2.csv").is_file()
