"""Gera relatório semanal automático de inteligência financeira da Benevente."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

BRT = timezone(timedelta(hours=-3))


def _pct(value: float | None) -> str:
    if value is None:
        return "—"
    return f"{value * 100:+.2f}%".replace(".", ",")


def build_weekly_report(
    root: Path,
    now: datetime | None = None,
) -> tuple[dict[str, Any], str, Path]:
    """Consolida radar, impacto na carteira e previsão vs realizado em Markdown e JSON."""
    now = (now or datetime.now(BRT)).astimezone(BRT)
    iso_year, iso_week, _ = now.isocalendar()
    week_label = f"{iso_year}-W{iso_week:02d}"

    web_dir = root / "web"
    radar = json.loads((web_dir / "event_radar.json").read_text(encoding="utf-8"))
    fva_path = web_dir / "forecast_vs_actual.json"
    fva = json.loads(fva_path.read_text(encoding="utf-8")) if fva_path.exists() else {}

    latest_run = (radar.get("consolidations") or [{}])[0]
    ranking = radar.get("portfolio_impact_ranking") or []
    if not ranking:
        ranking = [
            {
                "title": item.get("title", ""),
                "source": item.get("source", ""),
                "published_at": item.get("published_at", ""),
                "state": item.get("state", "normal"),
                "materiality": item.get("classification", {}).get("materiality", 0),
                "impact_score": item.get("portfolio_impact", {}).get("impact_score", item.get("classification", {}).get("materiality", 0)),
                "priority_band": item.get("portfolio_impact", {}).get("priority_band", "monitorar"),
                "impacted_tickers": item.get("classification", {}).get("impacted_tickers", []),
            }
            for item in (radar.get("latest_items") or [])[:10]
        ]

    profiles = fva.get("latest_by_profile", {})
    payload: dict[str, Any] = {
        "schema_version": "1.0.0",
        "week": week_label,
        "generated_at": now.isoformat(timespec="seconds"),
        "radar_state": radar.get("current_state", "desconhecido"),
        "latest_run": {
            "run_at": latest_run.get("run_at"),
            "new_items": latest_run.get("new_items", 0),
            "duplicates_merged": latest_run.get("duplicates_merged", 0),
            "sources_ok": latest_run.get("sources_ok", "0/0"),
            "collection": latest_run.get("collection", "desconhecido"),
        },
        "top_impact_events": ranking[:10],
        "forecast_vs_actual": {
            "as_of": fva.get("as_of"),
            "coverage_summary": fva.get("coverage_summary", {}),
            "profiles": profiles,
        },
        "policy": "Relatório informativo para revisão humana; não altera pesos nem transmite ordens.",
    }
    canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    payload["record_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    lines = [
        f"# Relatório Semanal de Inteligência Financeira — {week_label}",
        "",
        f"> Gerado em `{payload['generated_at']}` · Estado atual do radar: `{payload['radar_state']}`",
        "",
        "## 1. Resumo do Radar e Saúde das Fontes",
        "",
        f"- **Última consolidação**: `{payload['latest_run']['run_at'] or '—'}`",
        f"- **Coleta**: `{payload['latest_run']['collection']}` ({payload['latest_run']['sources_ok']} fontes OK)",
        f"- **Novos eventos na última execução**: {payload['latest_run']['new_items']} · **Duplicatas mescladas**: {payload['latest_run']['duplicates_merged']}",
        "",
        "## 2. Top Eventos por Impacto sobre a Carteira",
        "",
        "| Prioridade | Impacto | Materialidade | Tickers | Fonte | Evento |",
        "| --- | ---: | ---: | --- | --- | --- |",
    ]
    for item in ranking[:10]:
        tickers = ", ".join(item.get("impacted_tickers") or []) or "macro/geral"
        title = str(item.get("title", "")).replace("|", "\\|")
        source = str(item.get("source", "")).replace("|", "\\|")
        lines.append(
            f"| `{item.get('priority_band', 'monitorar')}` | {item.get('impact_score', 0)} | {item.get('materiality', 0)} | {tickers} | {source} | {title} |"
        )
    if not ranking:
        lines.append("| — | — | — | — | — | Nenhum evento ranqueado no período |")

    lines.extend([
        "",
        f"## 3. Previsão 2026 vs Resultado Efetivo (até `{fva.get('as_of') or '—'}`)",
        "",
        "| Perfil | Pregões | Realizado | p10 | p50 | p90 | Erro vs p50 (bps) | Posição na faixa |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for profile_name, pdata in profiles.items():
        lines.append(
            f"| `{profile_name}` | {pdata['sessions']} | {_pct(pdata['actual_return'])} | "
            f"{_pct(pdata['predicted_p10'])} | {_pct(pdata['predicted_p50'])} | {_pct(pdata['predicted_p90'])} | "
            f"{pdata['error_vs_p50_bps']:+.1f} | `{pdata['band_position']}` |"
        )
    if not profiles:
        lines.append("| — | — | — | — | — | — | — | Histórico ainda não gerado |")

    lines.extend([
        "",
        "## 4. Limitações e Governança",
        "",
        f"- {payload['policy']}",
        f"- Registro SHA-256: `{payload['record_sha256']}`",
        "",
    ])

    report_md = "\n".join(lines)
    md_path = root / "reports" / "weekly" / f"{week_label}.md"
    return payload, report_md, md_path


def write_weekly_report(root: Path, now: datetime | None = None) -> tuple[Path, Path, dict[str, Any]]:
    payload, report_md, md_path = build_weekly_report(root, now)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    with md_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(report_md)

    json_path = root / "web" / "weekly_intelligence_latest.json"
    with json_path.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    return md_path, json_path, payload


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args()
    md_path, json_path, payload = write_weekly_report(args.root.resolve())
    print(f"Relatório semanal {payload['week']} gerado em {md_path} e {json_path}")


if __name__ == "__main__":
    main()
