"""Local plugin loader enabling evaluation of indigenous (e.g., DRDO/SAG) algorithms in air-gapped networks."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from .base import CryptoProvider


def load_custom_provider_from_file(plugin_path: str | Path) -> CryptoProvider:
    """Load a local Python plugin module exposing `create_provider() -> CryptoProvider`.

    Designed for air-gapped environments where proprietary or indigenous shared-library
    wrappers (via ctypes/cffi) must be benchmarked locally without modifying Kavach-PQ core.
    """
    path = Path(plugin_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Plugin file not found: {path}")

    spec = importlib.util.spec_from_file_location(f"kavach_plugin_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not create module spec for plugin: {path}")

    module: Any = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if not hasattr(module, "create_provider"):
        raise AttributeError(f"Plugin {path.name} must define a `create_provider()` factory function.")

    provider = module.create_provider()
    if not hasattr(provider, "spec") or not hasattr(provider, "measure"):
        raise TypeError(f"Plugin {path.name} object must implement `spec` and `measure()`.")
    return provider
