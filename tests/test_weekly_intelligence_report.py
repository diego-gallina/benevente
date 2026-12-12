"""Testes para o relatório semanal automático de inteligência financeira."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("weekly_intelligence_report", ROOT / "tools" / "weekly_intelligence_report.py")
WEEKLY = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(WEEKLY)


def test_write_weekly_report_uses_lf_and_includes_sections(tmp_path: Path) -> None:
    web_dir = tmp_path / "web"
    web_dir.mkdir()
    (web_dir / "event_radar.json").write_bytes((ROOT / "web" / "event_radar.json").read_bytes())

    # Cria forecast_vs_actual mínimo para teste isolado
    fva = {
        "as_of": "2026-12-10",
        "coverage_summary": {"evaluated_profiles": 1, "all_profiles_within_band": 1},
        "latest_by_profile": {
            "ultraconservador": {
                "sessions": 235,
                "actual_return": 0.120179,
                "predicted_p10": 0.047569,
                "predicted_p50": 0.100283,
                "predicted_p90": 0.136077,
                "error_vs_p50_bps": 199.0,
                "band_position": "dentro_da_faixa",
            }
        },
    }
    (web_dir / "forecast_vs_actual.json").write_text(json.dumps(fva), encoding="utf-8")

    now = datetime(2026, 12, 12, 11, 0, tzinfo=WEEKLY.BRT)
    md_path, json_path, payload = WEEKLY.write_weekly_report(tmp_path, now=now)

    assert md_path.exists()
    assert json_path.exists()
    assert b"\r\n" not in json_path.read_bytes()
    content = md_path.read_text(encoding="utf-8")
    assert "Relatório Semanal de Inteligência Financeira" in content
    assert "Previsão 2026 vs Resultado Efetivo" in content
    assert "ultraconservador" in content
    assert len(payload["record_sha256"]) == 64
