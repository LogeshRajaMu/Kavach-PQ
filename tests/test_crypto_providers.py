"""Unit tests for cryptographic providers, FIPS byte sizes, round-trip verification, and local plugins."""

from pathlib import Path

from kavach_pq.crypto import ALGORITHM_CATALOG, get_provider, list_algorithms, load_custom_provider_from_file


def test_verified_nist_wire_sizes() -> None:
    expected = {
        "X25519": (32, 32),
        "Ed25519": (32, 64),
        "RSA-2048": (294, 256),
        "ML-KEM-768": (1184, 1088),
        "Hybrid-X25519-ML-KEM-768": (1216, 1120),
        "ML-KEM-1024": (1568, 1568),
        "ML-DSA-65": (1952, 3309),
        "SLH-DSA-SHA2-128s": (32, 7856),
        "HQC-128": (2249, 4433),
    }
    for alg, (pk_len, payload_len) in expected.items():
        spec = ALGORITHM_CATALOG[alg]
        assert spec.public_key_bytes == pk_len
        assert spec.payload_bytes == payload_len


def test_live_crypto_roundtrips() -> None:
    live_algs = [
        "X25519",
        "Ed25519",
        "RSA-2048",
        "ML-KEM-512",
        "ML-KEM-768",
        "ML-KEM-1024",
        "Hybrid-X25519-ML-KEM-768",
        "ML-DSA-44",
        "ML-DSA-65",
        "ML-DSA-87",
    ]
    for name in live_algs:
        res = get_provider(name).measure()
        assert res.verified_roundtrip is True
        assert res.public_key_bytes == ALGORITHM_CATALOG[name].public_key_bytes
        assert res.payload_bytes == ALGORITHM_CATALOG[name].payload_bytes
        assert res.execution_mode != "nist-spec-profile"


def test_role_filter_and_custom_plugin() -> None:
    kems = list_algorithms("KEM")
    sigs = list_algorithms("SIG")
    assert "ML-KEM-768" in kems and "ML-DSA-65" not in kems
    assert "ML-DSA-65" in sigs and "ML-KEM-768" not in sigs

    plugin_path = Path(__file__).resolve().parents[1] / "src" / "kavach_pq" / "examples" / "sample_custom_cipher.py"
    provider = load_custom_provider_from_file(plugin_path)
    res = provider.measure()
    assert res.execution_mode == "live-plugin"
    assert res.verified_roundtrip is True
    assert res.total_wire_bytes == 960 + 896
