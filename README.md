# PROATI Asset Manager

![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-E92063)
![SQLAlchemy 2.0](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![Coverage](https://img.shields.io/badge/Coverage-94%25-22c55e)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)

Sistema completo em Python para **inventário automatizado, controle de inspeções técnicas e gestão de reservas de equipamentos de TI escolares**, projetado para substituir planilhas manuais por uma aplicação real, leve, testada e pronta para rodar localmente em computadores da escola ou em containers Docker.

---

## O Problema Real

No dia a dia de equipes de suporte escolar (como o programa **PROATI**), notebooks, tablets e projetores compartilhados entre salas e turnos costumam ser controlados manualmente em planilhas e anotações avulsas. Na prática, isso gera:
- **Perda de histórico técnico** (sem registro cronológico de avarias de hardware/software ou envios à garantia);
- **Falta de telemetria real** (baterias degradadas, discos quase cheios ou placas de rede falhando descobertos só na hora da aula);
- **Conflitos de agendamento** e empréstimo acidental de equipamentos inutilizados ou aguardando formatação;
- **Retrabalho operacional** na passagem de bastão entre técnicos e na emissão de relatórios para a gestão.

---

## Funcionalidades Implementadas

### 1. Painel Web Interativo (`GET /`)
Servido diretamente pelo próprio FastAPI (zero build step / zero Node.js necessário para operar na escola):
- **Layout SaaS com barra lateral fixa:** navegação limpa entre `Inventário`, `Reservas`, `Planilhas CSV` e `Guia PROATI`, com contadores em tempo real, alternância **Tema Claro/Escuro** (`localStorage`) e atalho para o **API Swagger (`/docs`)**.
- **KPIs em tempo real:** total de ativos por tipo, disponibilidade da frota (`%`), reservas ativas no momento e contagem de alertas técnicos.
- **Barra visual de saúde do parque:** gráfico empilhado clicável por status (`Perfeito`, `Com Restrições`, `Diag. Pendente`, `Formatar`, `Manutenção / Garantia`, `Inutilizado`).
- **Inventário completo:**
  - Cadastro via modal (`+ Novo Ativo`) com **ID / Etiqueta**, **Número de Série (SN)**, **Patrimônio**, **Tipo** (`Notebook`, `Tablet`, `Desktop`, `Projetor`) e **Status**;
  - **Ordenação clicável por coluna com setas direcionais (`▲` / `▼`)** em `Ativo` (ordem numérica natural `1, 1T, 2, 2T...`), `SN / Patrimônio`, `Status` (agrupamento por estado) e `Telemetria & Saúde` (alertas e máquinas coletadas no topo);
  - **Paginação** (20 ativos por página), busca unificada (ID, SN, patrimônio, hostname ou SO), seletor `Todos / Notebooks / Tablets`, filtro de status e botão `Alertas`;
  - **Modal unificado `Gerenciar`** com abas **Inspeções** (histórico cronológico + registro de avarias) e **Editar Dados** (`PATCH` de SN/patrimônio/tipo/status e exclusão protegida).
- **Agenda de Reservas:**
  - Modal `+ Nova Reserva` com atalhos rápidos de duração (**1 aula · 50 min**, **2 aulas · 1h40**, **Turno · 4h**);
  - Sinalização visual `[BLOQUEADO]` para máquinas em manutenção/garantia, formatação ou inutilizadas;
  - Ordenação por coluna (`Ativo`, `Solicitante / Turma`, `Período`, `Status`), filtros por professor/turma/ativo e ações de 1 clique (**Devolver** / **Cancelar**).
- **Importação & Exportação CSV:** upload de planilhas existentes do Google Sheets/Excel e download filtrado por status.
- **Guia Rápido (PROATI):** aba interna de passagem de bastão documentando inicialização, coleta, inspeções e backup do banco.
- **White-label por `.env`:** personalização do nome da unidade escolar via variável `SCHOOL_NAME`, sem hardcode no código.

### 2. Agente Coletor Local Multiplataforma (`proati-collect`)
CLI executável em **Linux e Windows** que lê telemetria real da máquina via `psutil`, `platform` e `socket`:
- Coleta `hostname`, `SO`, `modelo/núcleos de CPU`, `RAM total`, `disco total/livre`, `nível de bateria / carregador` (tratando desktops sem bateria) e `conectividade de rede / IP` (sem travar offline).
- Opera em 3 modos: impressão JSON no terminal, salvamento em arquivo (`--output`) ou envio direto para a API (`--api-url`).

### 3. Regras de Negócio & Integridade (Backend)
- **Upsert idempotente de telemetria (`POST /api/v1/equipments/collect`):** cria ou atualiza dados de hardware sem sobrescrever o `status` manual definido pela equipe técnica.
- **Alertas automáticos (`health_alerts`):**
  - `LOW_DISK_SPACE` quando o espaço livre é `< 15%`;
  - `LOW_BATTERY` quando a bateria está `< 20%` fora da tomada;
  - `NETWORK_UNAVAILABLE` quando não há conectividade ativa.
- **Inspeções Append-Only:** preserva todo o histórico de vistorias e sincroniza `Equipment.status` atomicamente na mesma transação.
- **Motor de Reservas com Prevenção de Conflitos:**
  - Bloqueia (`409 Conflict — EQUIPMENT_UNAVAILABLE`) ativos com status `UNUSABLE`, `NEEDS_FORMAT` ou `MAINTENANCE` (incluindo *Garantia Acionada*);
  - Impede qualquer sobreposição entre reservas `ACTIVE` (`existing.starts_at < new.ends_at AND existing.ends_at > new.starts_at`), retornando `409 Conflict — RESERVATION_CONFLICT` com o ID da reserva conflitante;
  - Permite reservas adjacentes (ex.: `10:00–11:00` e `11:00–12:00`) e libera imediatamente a janela ao registrar devolução ou cancelamento;
  - Valida intervalo (`ends_at > starts_at`, retornando `422 Unprocessable Entity` em janelas inválidas).
- **Importador CSV Tolerante & Idempotente:** reconhece cabeçalhos com acentos, maiúsculas ou quebras de linha (`Id`, `SN (Número de Série)`, `Patrimônio`, `Tipo`, `Status`, `Avarias...`, `Data inspeção`), converte `"Note"` → `"Notebook"`, mapeia `"Garantia Acionada"` → `MAINTENANCE` preservando o rótulo original em `notes`, não aborta o lote por linhas inválidas e evita duplicar inspeções em reimportações.
- **Erros Padronizados:** toda exceção de domínio retorna JSON estruturado `{"error": {"code", "message", "details"}}`.

---

## Arquitetura

```mermaid
flowchart LR
    UI["Painel Web Interativo<br/>(HTML/CSS/JS em GET /)"] -->|Fetch /api/v1| API
    CLI["Coletor Local CLI<br/>(proati-collect / psutil)"] -->|POST /equipments/collect| API
    CSV["Planilhas CSV<br/>(Sheets / Excel)"] -->|POST /reports/import-csv| API

    subgraph Backend["FastAPI — Monólito Modular em Camadas (src/proati)"]
        API["API Routes (v1)<br/>Validação Pydantic v2"] --> SVC["Services<br/>Regras de Negócio & Alertas"]
        SVC --> ORM["SQLAlchemy 2.0 ORM<br/>Equipment · Inspection · Reservation"]
    end

    ORM --> DB[("SQLite (uso local 1-clique)<br/>ou PostgreSQL 16 (Docker)")]
```

### Estrutura do Projeto

```text
proati-asset-manager/
├── .github/workflows/ci.yml      # CI: Ruff lint/format + Pytest com cobertura >= 80%
├── docs/SPEC.md                  # Especificação completa (PRD, regras e contratos)
├── examples/sample_inventory.csv # Planilha sintética anonimizada para testes/demo
├── scripts/
│   ├── iniciar_proati.bat        # Launcher 1-clique para Windows (abre o navegador)
│   └── iniciar_proati.sh         # Launcher 1-clique para Linux
├── src/proati/
│   ├── main.py                   # App factory FastAPI, lifespan, /health, /meta, UI /
│   ├── core/                     # Settings (.env), DB engine, logging, DomainError
│   ├── models/                   # Enums + ORM SQLAlchemy 2.0 (Equipment/Inspection/Reservation)
│   ├── schemas/                  # Contratos Pydantic v2
│   ├── services/                 # Regras de negócio, CSV parser e relatórios
│   ├── api/v1/                   # Rotas REST finas e documentadas
│   ├── collector/                # Coletor cross-platform (psutil) + CLI proati-collect
│   └── static/index.html         # Painel web completo (Dark/Light, sem build externo)
├── tests/
│   ├── unit/                     # Coletor (mocks), parser CSV e cálculo de alertas
│   └── integration/              # API ponta a ponta em SQLite in-memory (28 testes)
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## Endpoints da API (`/api/v1`)

Documentação interativa disponível em `/docs` (Swagger UI) e `/redoc`.

| Método | Rota | Descrição |
| :--- | :--- | :--- |
| `GET` | `/` | Painel web interativo |
| `GET` | `/health` | Healthcheck da API e conectividade com banco |
| `GET` | `/api/v1/meta` | Metadados da instância (`school_name`, versão) |
| `POST` | `/api/v1/equipments` | Cadastra ativo manualmente (`asset_tag`, `serial_number`, `patrimony_number`, `type`, `status`) |
| `POST` | `/api/v1/equipments/collect` | Upsert de telemetria vindo do coletor local (`201`/`200` + `health_alerts`) |
| `GET` | `/api/v1/equipments` | Lista ativos com filtros (`status`, `equipment_type`, `search`, `has_alerts`, paginação) |
| `GET` | `/api/v1/equipments/{asset_tag}` | Detalhes do ativo, alertas e histórico completo de inspeções |
| `PATCH` | `/api/v1/equipments/{asset_tag}` | Atualiza SN, patrimônio, tipo ou status |
| `DELETE` | `/api/v1/equipments/{asset_tag}` | Remove ativo e cascateia registros vinculados |
| `POST` | `/api/v1/equipments/{asset_tag}/inspections` | Registra inspeção append-only e sincroniza status |
| `GET` | `/api/v1/equipments/{asset_tag}/inspections` | Histórico de inspeções (mais recente primeiro) |
| `POST` | `/api/v1/reservations` | Cria reserva com bloqueio de status e detecção de conflito |
| `GET` | `/api/v1/reservations` | Lista reservas com filtros (`asset_tag`, `status`, janela temporal) |
| `POST` | `/api/v1/reservations/{id}/return` | Registra devolução e libera o horário |
| `POST` | `/api/v1/reservations/{id}/cancel` | Cancela reserva ativa e libera o horário |
| `POST` | `/api/v1/reports/import-csv` | Importa planilha CSV (retorna criados, atualizados, inspeções e erros por linha) |
| `GET` | `/api/v1/reports/export-csv` | Exporta planilha CSV (UTF-8 com BOM, pronta para Excel/Sheets) |
| `GET` | `/api/v1/reports/summary` | Resumo gerencial da frota, disponibilidade e alertas |

---

## Como Rodar

### Opção 1 — 1 Clique (Uso diário na escola)
- **Windows:** dê duplo clique em `scripts\iniciar_proati.bat` (cria o `.venv`, instala as dependências na primeira vez e abre o painel em `http://127.0.0.1:8000`).
- **Linux:** execute `./scripts/iniciar_proati.sh`.

### Opção 2 — Manual (Desenvolvimento com SQLite)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn proati.main:app --reload
```

Acesse o painel em `http://localhost:8000` e o Swagger em `http://localhost:8000/docs`.

### Opção 3 — Docker Compose (API + PostgreSQL 16)

```bash
docker compose up --build
```

---

## Exemplos de Uso (CLI e API)

```bash
# 1. Coletar diagnóstico da máquina local e exibir JSON
proati-collect --asset-tag NB-01 --type Notebook

# 2. Coletar e enviar direto para o servidor da escola
proati-collect --asset-tag NB-01 --type Notebook --api-url http://localhost:8000

# 3. Importar a planilha sintética de exemplo e consultar o resumo da frota
curl -X POST http://localhost:8000/api/v1/reports/import-csv \
  -F "file=@examples/sample_inventory.csv"

curl http://localhost:8000/api/v1/reports/summary
```

---

## Testes, Cobertura e CI/CD

```bash
ruff check .
ruff format --check .
pytest --cov=src/proati --cov-report=term-missing --cov-fail-under=80
```

- **28 testes automatizados** (unitários + integração com SQLite in-memory isolado via `StaticPool`), rodando em `< 1s` com **~94% de cobertura**.
- **GitHub Actions** (`.github/workflows/ci.yml`) executa `ruff check`, `ruff format --check` e `pytest --cov-fail-under=80` automaticamente a cada `push` e `pull_request` na `main`.

---

## Decisões Técnicas & Privacidade

- **Monólito modular em camadas (`api → services → models`):** mantém toda regra de negócio desacoplada das rotas HTTP, garantindo alta testabilidade sem complexidade artificial de microsserviços.
- **UI embarcada sem build externo:** entregar o painel como HTML/CSS/JS puro servido pelo FastAPI elimina a necessidade de instalar Node.js nos computadores da escola, permitindo inicialização em 1 clique.
- **Portabilidade SQLite + PostgreSQL:** o mesmo código SQLAlchemy 2.0 roda em zero-setup com SQLite no computador local e escala para PostgreSQL 16 no Docker Compose.
- **Privacidade por padrão:** o repositório público contém apenas dados sintéticos e anonimizados (`examples/sample_inventory.csv`). Arquivos reais (`.env`, `*.db`, `data_local/`) ficam fora do versionamento via `.gitignore`.

---

## Roadmap — Evolução para Produto Completo

O projeto já resolve integralmente o fluxo local da equipe PROATI, e sua arquitetura desacoplada foi preparada para evoluir de forma incremental caso a escola queira adotar operação multiusuário online:

1. **Autoatendimento de Reservas pelo Celular (Professores):**
   - *Rede local (custo zero):* iniciar o servidor com `--host 0.0.0.0` no PC da escola para que professores na mesma rede Wi-Fi escolar reservem equipamentos direto do celular.
   - *Operação em nuvem:* deploy do container Docker (Render, Railway ou VPS) com **PostgreSQL gerenciado**, permitindo reservas de qualquer lugar fora da escola.
2. **Etiquetas com QR Code por Equipamento:** geração automática de QR Codes apontando para a ficha do ativo, permitindo que o técnico escaneie o notebook/tablet com o celular para abrir o histórico de inspeções ou registrar uma avaria na hora.
3. **Autenticação & Controle de Acesso (RBAC):** login com JWT diferenciando perfis (`PROATI / Admin` com gestão total vs. `Professor` com permissão apenas para solicitar/cancelar as próprias reservas).
4. **Notificações Automáticas:** alertas por e-mail ou webhook (Telegram/WhatsApp) avisando sobre reservas confirmadas, devoluções pendentes no fim do turno e máquinas com alertas críticos de bateria/disco.
5. **Empacotamento Standalone do Coletor (`PyInstaller`):** gerar `proati-collect.exe` para rodar via pendrive nos notebooks da escola sem precisar instalar Python previamente.

---

## Overview (English)

**PROATI Asset Manager** is a full-stack Python backend, cross-platform hardware telemetry CLI, and zero-dependency web dashboard built with **FastAPI, Pydantic v2, SQLAlchemy 2.0, SQLite/PostgreSQL, Docker Compose, and GitHub Actions**.

Designed to modernize school IT inventory management, it replaces error-prone manual spreadsheets with automated machine diagnostics (`psutil`), serial/asset-tag tracking, append-only inspection history, conflict-free reservation scheduling (blocking unavailable/warranty assets and overlapping windows), tolerant & idempotent CSV import/export, and 1-click Windows/Linux launch scripts — backed by **28 automated tests (~94% coverage)** and automated CI.
