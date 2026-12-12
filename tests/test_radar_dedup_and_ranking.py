"""Testes de deduplicação semântica/URL, alertas únicos e ranking de impacto na carteira."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SPEC_RADAR = importlib.util.spec_from_file_location("update_event_radar", ROOT / "tools" / "update_event_radar.py")
RADAR = importlib.util.module_from_spec(SPEC_RADAR)
assert SPEC_RADAR and SPEC_RADAR.loader
SPEC_RADAR.loader.exec_module(RADAR)

SPEC_IMPACT = importlib.util.spec_from_file_location("portfolio_impact", ROOT / "tools" / "portfolio_impact.py")
IMPACT = importlib.util.module_from_spec(SPEC_IMPACT)
assert SPEC_IMPACT and SPEC_IMPACT.loader
SPEC_IMPACT.loader.exec_module(IMPACT)


def _google_event(identifier: str, source: str, title: str, token: str, published_at: str) -> dict:
    return {
        "id": identifier,
        "source": source,
        "source_type": "noticia_descoberta",
        "source_tier": "fonte_secundaria_a_confirmar",
        "title": title,
        "summary": title,
        "url": f"https://news.google.com/rss/articles/{token}?oc=5",
        "published_at": published_at,
    }


def test_deduplica_google_news_com_tokens_diferentes_e_titulos_proximos() -> None:
    now = datetime(2026, 12, 12, 12, 10, tzinfo=RADAR.BRT)
    e1 = _google_event(
        "id1",
        "SBT News",
        "Maílson prevê pausa na Selic e crise fiscal pior que Dilma",
        "CBMipAFBVV95_TOKEN_1",
        "2026-11-04T21:00:00-03:00",
    )
    e2 = _google_event(
        "id2",
        "SBT News",
        "Maílson prevê pausa na Selic e crise fiscal pior que Dilma",
        "CBMipAFBVV95_TOKEN_2",
        "2026-11-05T10:30:00-03:00",
    )
    e3 = _google_event(
        "id3",
        "Money Times",
        "B3 (B3SA3) prepara recompra de até 195 milhões de ações e prevê distribuir até 110% do lucro",
        "CBMipAFBVV95_TOKEN_3",
        "2026-12-11T08:59:00-03:00",
    )
    e4 = _google_event(
        "id4",
        "Seu Dinheiro",
        "B3 (B3SA3) aprova recompra de 195 milhões de ações e mira distribuir até 110% do lucro",
        "CBMipAFBVV95_TOKEN_4",
        "2026-12-11T10:56:00-03:00",
    )

    first = RADAR.build_radar({}, now, [e1, e2, e3, e4], [{"source": "teste", "status": "ok", "items": 4}])
    assert first["consolidations"][0]["new_items"] == 2
    assert first["consolidations"][0]["duplicates_merged"] == 2
    assert len(first["events"]) == 2
    assert "api" not in json.dumps(first).lower()

    # Segunda execução traz a mesma notícia com novo ID e novo token do Google News
    e1_repeat = _google_event(
        "id1_novo",
        "SBT News",
        "Maílson prevê pausa na Selic e crise fiscal pior que Dilma",
        "CBMipAFBVV95_TOKEN_99",
        "2026-11-05T21:00:00-03:00",
    )
    second = RADAR.build_radar(first, now, [e1_repeat], [{"source": "teste", "status": "ok", "items": 1}])
    assert second["consolidations"][0]["new_items"] == 0
    assert second["consolidations"][0]["duplicates_merged"] == 1
    assert len(second["events"]) == 2


def test_new_critical_items_nao_realerta_historia_ja_alertada() -> None:
    now = datetime(2026, 12, 12, 12, 10, tzinfo=RADAR.BRT)
    crit = _google_event(
        "c1",
        "Valor",
        "VIVA3 anuncia recuperação judicial e investigação por fraude",
        "TOKEN_A",
        "2026-12-12T09:00:00-03:00",
    )
    first = RADAR.build_radar({}, now, [crit], [{"source": "teste", "status": "ok", "items": 1}], portfolio_tickers=("VIVA3",))
    assert len(first["new_critical_items"]) == 1

    crit_repeat = _google_event(
        "c2",
        "Valor",
        "VIVA3 anuncia recuperação judicial e investigação por fraude",
        "TOKEN_B",
        "2026-12-12T11:00:00-03:00",
    )
    second = RADAR.build_radar(first, now, [crit_repeat], [{"source": "teste", "status": "ok", "items": 1}], portfolio_tickers=("VIVA3",))
    assert second["new_critical_items"] == []


def test_ranking_de_impacto_prioriza_peso_na_carteira() -> None:
    weights = IMPACT.load_profile_weights(ROOT / "web")
    assert "arrojado" in weights
    assert weights["arrojado"]["VIVA3"] > weights["arrojado"]["LEVE3"]

    ev_viva = {
        "id": "viva",
        "story_key": "sk1",
        "title": "VIVA3 anuncia resultado abaixo do esperado com prejuízo",
        "summary": "Queda de margem",
        "source": "CVM",
        "source_tier": "primaria_oficial",
        "published_at": "2026-12-12T10:00:00-03:00",
        "state": "alerta",
        "classification": {
            "materiality": 70,
            "confidence": 0.9,
            "impact": "negativo",
            "impacted_tickers": ["VIVA3"],
        },
    }
    ev_leve = {
        "id": "leve",
        "story_key": "sk2",
        "title": "LEVE3 anuncia resultado abaixo do esperado com prejuízo",
        "summary": "Queda de margem",
        "source": "CVM",
        "source_tier": "primaria_oficial",
        "published_at": "2026-12-12T10:00:00-03:00",
        "state": "alerta",
        "classification": {
            "materiality": 70,
            "confidence": 0.9,
            "impact": "negativo",
            "impacted_tickers": ["LEVE3"],
        },
    }
    ranking = IMPACT.rank_portfolio_impact([ev_leve, ev_viva], weights, ("VIVA3", "LEVE3"))
    assert ranking[0]["id"] == "viva"
    assert ranking[0]["impact_score"] > ranking[1]["impact_score"]
    assert ranking[0]["max_profile_weight"] > ranking[1]["max_profile_weight"]
