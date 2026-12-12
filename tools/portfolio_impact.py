"""Calcula impacto de eventos do radar sobre os perfis publicados da carteira."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

PROFILE_ORDER = ("arrojado", "equilibrado", "conservador", "ultraconservador")
MACRO_KEYWORDS: dict[str, tuple[str, ...]] = {
    "juros_selic": ("copom", "selic", "taxa basica", "juros", "banco central"),
    "inflacao": ("inflacao", "ipca", "igpm", "precos"),
    "cambio": ("cambio", "dolar", "ptax", "divisa"),
    "fiscal": ("fiscal", "arcabouco", "divida publica", "meta fiscal", "orcamento"),
    "mercado_b3": ("ibovespa", "b3", "circuit breaker", "bolsa"),
}


def _strip_basic(text: str) -> str:
    import unicodedata

    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def load_profile_weights(web_directory: Path) -> dict[str, dict[str, float]]:
    """Carrega pesos por ticker em cada perfil publicado."""
    weights: dict[str, dict[str, float]] = {}
    for profile in PROFILE_ORDER:
        path = web_directory / f"live_performance_{profile}.json"
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        profile_map: dict[str, float] = {}
        for item in data.get("holdings", []):
            ticker = str(item.get("ticker") or "").upper()
            if ticker:
                profile_map[ticker] = float(item.get("weight") or 0.0)
        if not profile_map:
            definitions = data.get("portfolio_definitions", {})
            allocation = (definitions.get("benevente2") or definitions.get("benevente1") or {}).get("target_allocation", [])
            for item in allocation:
                ticker = str(item.get("ticker") or "").upper()
                if ticker and ticker != "CDI":
                    profile_map[ticker] = float(item.get("weight") or 0.0)
        if data.get("cdi_weight") is not None:
            profile_map["CDI"] = float(data["cdi_weight"])
        if profile_map:
            weights[profile] = profile_map

    if not weights:
        legacy = web_directory / "live_performance.json"
        if legacy.exists():
            data = json.loads(legacy.read_text(encoding="utf-8"))
            profile_map = {
                str(item.get("ticker") or "").upper(): float(item.get("weight") or 0.0)
                for item in data.get("holdings", [])
                if item.get("ticker")
            }
            if data.get("cdi_weight") is not None:
                profile_map["CDI"] = float(data["cdi_weight"])
            if profile_map:
                weights["padrao"] = profile_map
    return weights


def detect_macro_channel(text: str) -> str:
    normalized = _strip_basic(text)
    for channel, terms in MACRO_KEYWORDS.items():
        if any(term in normalized for term in terms):
            return channel
    return "nenhum"


def evaluate_portfolio_impact(
    event: dict[str, Any],
    profile_weights: dict[str, dict[str, float]],
    portfolio_tickers: Iterable[str] = (),
) -> dict[str, Any]:
    """Calcula escore de impacto sobre os perfis sem usar termos proibidos."""
    classification = event.get("classification") or {}
    materiality = float(classification.get("materiality") or 0.0)
    confidence = float(classification.get("confidence") or 0.5)
    impact_dir = str(classification.get("impact") or "incerto").lower()
    raw_tickers = list(classification.get("impacted_tickers") or [])
    if not raw_tickers and portfolio_tickers:
        haystack = f"{event.get('title', '')} {event.get('summary', '')}".upper()
        raw_tickers = [t for t in portfolio_tickers if t.upper() in haystack]
    tickers = list(dict.fromkeys(str(t).upper() for t in raw_tickers if t))

    affected_profiles: list[dict[str, Any]] = []
    max_weight = 0.0
    for profile, weights_map in profile_weights.items():
        matched = [t for t in tickers if t in weights_map and weights_map[t] > 0]
        direct_weight = round(sum(weights_map[t] for t in matched), 6)
        if matched:
            max_weight = max(max_weight, direct_weight)
            affected_profiles.append({
                "profile": profile,
                "direct_weight": direct_weight,
                "tickers": matched,
            })

    text = f"{event.get('title', '')} {event.get('summary', '')}"
    macro_channel = detect_macro_channel(text)
    weight_boost = min(20.0, max_weight * 100.0 * 0.8)
    macro_boost = 8.0 if macro_channel != "nenhum" else 0.0
    tier_mult = 1.1 if event.get("source_tier") == "primaria_oficial" else 1.0
    dir_mult = 1.05 if impact_dir == "negativo" else 1.0
    conf_factor = 0.7 + 0.3 * max(0.0, min(1.0, confidence))

    raw_score = (materiality * 0.72 + weight_boost + macro_boost) * tier_mult * dir_mult * conf_factor
    impact_score = round(max(0.0, min(100.0, raw_score)), 2)

    if impact_score >= 75:
        band = "critica_carteira"
    elif impact_score >= 55:
        band = "alta_carteira"
    elif impact_score >= 35:
        band = "monitorar"
    else:
        band = "informativo"

    return {
        "impact_score": impact_score,
        "priority_band": band,
        "max_profile_weight": round(max_weight, 6),
        "affected_profiles": affected_profiles,
        "macro_channel": macro_channel,
    }


def rank_portfolio_impact(
    events: list[dict[str, Any]],
    profile_weights: dict[str, dict[str, float]],
    portfolio_tickers: Iterable[str] = (),
    limit: int = 15,
) -> list[dict[str, Any]]:
    """Enriquece eventos com impacto na carteira e retorna ranking top N."""
    ranked: list[dict[str, Any]] = []
    for event in events:
        impact = evaluate_portfolio_impact(event, profile_weights, portfolio_tickers)
        event["portfolio_impact"] = impact
        ranked.append({
            "id": event["id"],
            "story_key": event.get("story_key", ""),
            "title": event["title"],
            "source": event["source"],
            "published_at": event.get("published_at", ""),
            "state": event.get("state", "normal"),
            "materiality": event.get("classification", {}).get("materiality", 0),
            "impact_direction": event.get("classification", {}).get("impact", "incerto"),
            "impacted_tickers": event.get("classification", {}).get("impacted_tickers", []),
            "impact_score": impact["impact_score"],
            "priority_band": impact["priority_band"],
            "max_profile_weight": impact["max_profile_weight"],
            "macro_channel": impact["macro_channel"],
        })
    ranked.sort(
        key=lambda item: (item["impact_score"], item["materiality"], item["published_at"]),
        reverse=True,
    )
    return ranked[:limit]
