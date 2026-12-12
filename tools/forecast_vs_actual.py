"""Mantém histórico append-only de previsões (forecast_2026) versus resultados efetivos."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BRT = timezone(timedelta(hours=-3))
PROFILE_ORDER = ("arrojado", "equilibrado", "conservador", "ultraconservador")


def interpolate_band(band: list[dict[str, Any]], sessions: int) -> dict[str, float]:
    """Interpola p10, p50 e p90 na grade de pregões de forecast_2026.json."""
    if not band:
        raise ValueError("Faixa de previsão vazia.")
    ordered = sorted(band, key=lambda item: int(item["sessions"]))
    if sessions <= ordered[0]["sessions"]:
        point = ordered[0]
        return {"p10": float(point["p10"]), "p50": float(point["p50"]), "p90": float(point["p90"])}
    if sessions >= ordered[-1]["sessions"]:
        point = ordered[-1]
        return {"p10": float(point["p10"]), "p50": float(point["p50"]), "p90": float(point["p90"])}
    for left, right in zip(ordered, ordered[1:]):
        if left["sessions"] <= sessions <= right["sessions"]:
            if left["sessions"] == right["sessions"]:
                return {"p10": float(left["p10"]), "p50": float(left["p50"]), "p90": float(left["p90"])}
            alpha = (sessions - left["sessions"]) / (right["sessions"] - left["sessions"])
            return {
                key: round(float(left[key]) + alpha * (float(right[key]) - float(left[key])), 6)
                for key in ("p10", "p50", "p90")
            }
    raise RuntimeError("Falha inesperada na interpolação da faixa.")


def evaluate_profiles(web_directory: Path) -> tuple[str, dict[str, dict[str, Any]], dict[str, Any]]:
    """Compara cada perfil publicado contra sua faixa de previsão."""
    forecast_path = web_directory / "forecast_2026.json"
    forecast = json.loads(forecast_path.read_text(encoding="utf-8"))
    profiles_data = forecast.get("profiles", {})
    late_profiles = set(forecast.get("late_band", {}).get("profiles", []))

    results: dict[str, dict[str, Any]] = {}
    dates: list[str] = []

    for profile in PROFILE_ORDER:
        if profile not in profiles_data:
            continue
        f_prof = profiles_data[profile]
        live_path = web_directory / f"live_performance_{profile}.json"
        live = json.loads(live_path.read_text(encoding="utf-8")) if live_path.exists() else {}
        summary = live.get("summary", {})
        now_entry = f_prof.get("now", {})
        realised_series = f_prof.get("realised", [])

        through = str(live.get("through") or now_entry.get("date") or "")
        if through:
            dates.append(through)

        sessions = int(now_entry.get("sessions") or len(realised_series) or 0)
        if summary.get("portfolio_return") is not None:
            actual_return = float(summary["portfolio_return"])
        elif now_entry.get("realised") is not None:
            actual_return = float(now_entry["realised"])
        elif realised_series:
            actual_return = float(realised_series[-1]["r"])
        else:
            actual_return = 0.0

        if now_entry and int(now_entry.get("sessions", -1)) == sessions:
            p10 = float(now_entry["p10"])
            p50 = float(now_entry["p50"])
            p90 = float(now_entry["p90"])
        else:
            interp = interpolate_band(f_prof.get("band", []), sessions)
            p10, p50, p90 = interp["p10"], interp["p50"], interp["p90"]

        within_band = bool(p10 <= actual_return <= p90)
        band_position = (
            "dentro_da_faixa" if within_band else "abaixo_p10" if actual_return < p10 else "acima_p90"
        )
        error_bps = round((actual_return - p50) * 10000.0, 1)
        cdi_return = float(summary["cdi_return"]) if summary.get("cdi_return") is not None else None
        excess_cdi_bps = round((actual_return - cdi_return) * 10000.0, 1) if cdi_return is not None else None

        results[profile] = {
            "through": through,
            "sessions": sessions,
            "actual_return": round(actual_return, 6),
            "predicted_p10": round(p10, 6),
            "predicted_p50": round(p50, 6),
            "predicted_p90": round(p90, 6),
            "error_vs_p50_bps": error_bps,
            "excess_vs_cdi_bps": excess_cdi_bps,
            "maximum_drawdown": round(float(summary["maximum_drawdown"]), 6) if summary.get("maximum_drawdown") is not None else None,
            "within_band": within_band,
            "band_position": band_position,
            "band_declared_before_year": bool(f_prof.get("band_declared_before_year", False)),
            "in_late_band_group": profile in late_profiles,
        }

    as_of = max(dates) if dates else datetime.now(BRT).date().isoformat()
    main_profiles = [v for k, v in results.items() if not v["in_late_band_group"]]
    coverage_summary = {
        "evaluated_profiles": len(results),
        "main_profiles_evaluated": len(main_profiles),
        "main_profiles_within_band": sum(1 for v in main_profiles if v["within_band"]),
        "all_profiles_within_band": sum(1 for v in results.values() if v["within_band"]),
        "late_band_profiles": sorted(late_profiles),
    }
    return as_of, results, coverage_summary


def update_history(web_directory: Path, output: Path | None = None, now: datetime | None = None) -> dict[str, Any]:
    """Atualiza web/forecast_vs_actual.json preservando histórico idempotente por data."""
    now = now or datetime.now(BRT)
    output_path = output or (web_directory / "forecast_vs_actual.json")
    previous = json.loads(output_path.read_text(encoding="utf-8")) if output_path.exists() else {}

    as_of, profiles_eval, coverage = evaluate_profiles(web_directory)
    snapshot = {
        "as_of": as_of,
        "recorded_at": now.astimezone(BRT).isoformat(timespec="seconds"),
        "coverage": coverage,
        "profiles": profiles_eval,
    }

    existing_snapshots = [
        snap for snap in previous.get("snapshots", []) if snap.get("as_of") != as_of
    ]
    snapshots = sorted([snapshot, *existing_snapshots], key=lambda item: str(item.get("as_of", "")), reverse=True)[:120]

    document: dict[str, Any] = {
        "schema_version": "1.0.0",
        "generated_at": now.astimezone(BRT).isoformat(timespec="seconds"),
        "as_of": as_of,
        "methodology_note": (
            "Compara retorno realizado em live_performance_*.json contra faixas p10/p50/p90 de forecast_2026.json. "
            "Perfis marcados em late_band_profiles ficam separados da contagem de cobertura ex-ante."
        ),
        "coverage_summary": coverage,
        "latest_by_profile": profiles_eval,
        "snapshots": snapshots,
    }
    canonical = json.dumps(document, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    document["record_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(document, ensure_ascii=False, indent=2) + "\n")
    return document


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-dir", type=Path, default=Path("web"))
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    doc = update_history(args.web_dir, args.output)
    cov = doc["coverage_summary"]
    print(f"Histórico forecast vs actual ({doc['as_of']}): {cov['all_profiles_within_band']}/{cov['evaluated_profiles']} na faixa.")


if __name__ == "__main__":
    main()
