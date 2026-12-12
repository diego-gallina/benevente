# Benevente — Instruções de Agentes (`AGENTS.md`)

Este arquivo é a fonte única de verdade operacional para **Codex**, **Claude Code**, **Gemini CLI** e **Antigravity** neste repositório.

## Propósito e Stack
- **Projeto (ID Obsidian)**: `benevente`
- **Stack principal**: Python 3.12 + HTML/CSS/JS estático (Vercel)

## Comandos Locais Obrigatórios (antes de push/PR)
```powershell
python -m pytest tests/test_event_radar.py tests/test_seguranca_do_site.py tests/test_radar_dedup_and_ranking.py tests/test_forecast_vs_actual.py tests/test_weekly_intelligence_report.py -q
```

## Guardrails de Segurança, Dados e Cota
- Nunca commitar segredos, tokens, credenciais, arquivos `.env`, extratos reais ou dados pessoais.
- Em repositórios privados, evitar pushes desnecessários ou PRs fora de `draft` que consumam cota do GitHub Actions sem validação local completa.
- Nunca fabricar resultados de testes ou métricas de API não executadas.

## Continuidade com o Obsidian (Multi-IA)
Ao iniciar ou concluir trabalho relevante neste projeto, registre a passagem no cofre `Obsidian DGO` a partir da pasta `IA`:

```powershell
python .\Ferramentas\continuidade.py ler benevente
python .\Ferramentas\continuidade.py atualizar benevente --revisao <REVISAO> --origem <Codex|Claude|Gemini|Antigravity> --arquivo <RESUMO_MD> --fonte "<COMMIT_OU_PR>" --proximo-passo "<PROXIMO_PASSO>"
```

Em caso de conflito de revisão, releia a ficha e a última passagem antes de reconciliar e gravar novamente.
