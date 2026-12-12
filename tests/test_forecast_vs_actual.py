"""Testes para histórico de previsões vs resultados efetivos."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("forecast_vs_actual", ROOT / "tools" / "forecast_vs_actual.py")
FVA = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(FVA)


def test_interpolate_band_exact_and_midpoint() -> None:
    band = [
        {"sessions": 5, "p10": -0.01, "p50": 0.01, "p90": 0.03},
        {"sessions": 10, "p10": 0.0, "p50": 0.02, "p90": 0.05},
    ]
    exact = FVA.interpolate_band(band, 5)
    assert exact["p50"] == 0.01
    mid = FVA.interpolate_band(band, 7)
    assert mid["p10"] < 0.0
    assert 0.01 < mid["p50"] < 0.02


def test_update_history_real_profiles_is_idempotent(tmp_path: Path) -> None:
    web_copy = tmp_path / "web"
    web_copy.mkdir()
    for fname in (
        "forecast_2026.json",
        "live_performance_arrojado.json",
        "live_performance_equilibrado.json",
        "live_performance_conservador.json",
        "live_performance_ultraconservador.json",
    ):
        (web_copy / fname).write_bytes((ROOT / "web" / fname).read_bytes())

    now = datetime(2026, 12, 12, 12, 0, tzinfo=FVA.BRT)
    out = web_copy / "forecast_vs_actual.json"
    doc1 = FVA.update_history(web_copy, out, now=now)
    doc2 = FVA.update_history(web_copy, out, now=now)

    assert len(doc1["latest_by_profile"]) == 4
    assert len(doc1["snapshots"]) == 1
    assert len(doc2["snapshots"]) == 1
    assert doc1["coverage_summary"]["late_band_profiles"] == ["ultraconservador"]
    assert len(doc2["record_sha256"]) == 64
    raw = json.loads(out.read_text(encoding="utf-8"))
    assert raw["as_of"] == doc1["as_of"]
