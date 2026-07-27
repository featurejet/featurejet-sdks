from __future__ import annotations

import tomllib
from pathlib import Path

import featurejet


def test_version_matches_pyproject() -> None:
    with (Path(__file__).resolve().parents[1] / "pyproject.toml").open("rb") as handle:
        pyproject = tomllib.load(handle)
    assert featurejet.__version__ == pyproject["project"]["version"]


def test_version_is_exported() -> None:
    assert "__version__" in featurejet.__all__
