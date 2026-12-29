# SPEC — PROATI Asset Manager (Arquitetura & Requisitos Técnicos)

> **Propósito deste documento:** Especificação técnica autocontida (*PRD + Arquitetura + Contrato de API + Regras de Negócio + Plano de Testes*) para o sistema **PROATI Asset Manager**.

---

## 1. Princípios de Engenharia

1. **Simplicidade e Fidelidade ao Escopo:** Monólito modular em camadas (`api → services → models`), evitando complexidade acidental desnecessária (microsserviços, filas distribuídas ou build chains pesados) para manter operação leve na escola.
2. **Código Limpo e Tipado:** Type hints completos, modelos Pydantic v2, separação estrita entre rotas HTTP, lógica de domínio e persistência SQLAlchemy 2.0.
3. **Privacidade e Anonimização:** O repositório público contém apenas dados sintéticos e anonimizados em `examples/` e `tests/`; arquivos locais de operação (`.env`, `*.db`, `data_local/`) permanecem fora do controle de versão via `.gitignore`.
4. **Cross-Platform (Linux + Windows):** O coletor local roda em **Linux** (desenvolvimento/Docker/CI) e **Windows** (notebooks escolares), tratando de forma graciosa desktops sem bateria e execução offline.
5. **Qualidade de Produção:** Configuração via `pydantic-settings`, logging estruturado, respostas de erro consistentes e documentação OpenAPI (`/docs`).

---

## 2. Contexto do Problema & Solução

### 2.1. Problema Real Resolvido
No gerenciamento de equipamentos de TI em ambientes escolares (notebooks, tablets e projetores de uso compartilhado em laboratórios e salas de aula), o controle normalmente é feito em planilhas manuais contendo ID de patrimônio, tipo de equipamento, avarias funcionais (software/hardware), avarias físicas, status operacional, data da última inspeção e reservas manuais. Isso gera:
- **Falta de visibilidade técnica atualizada** (bateria degradada, disco cheio, falhas de rede, SO desatualizado);
- **Risco de conflito de reservas** ou empréstimo de máquinas `Inutilizadas` / que precisam de formatação;
- **Retrabalho manual** na consolidação de relatórios de manutenção.

### 2.2. Solução
O **PROATI Asset Manager** resolve esse fluxo com 3 pilares integrados em um único repositório Python:
1. **Agente Coletor Local (CLI):** executa na máquina alvo, coleta telemetria real de hardware/SO/bateria/disco/rede e envia (via HTTP) para a API ou salva em JSON.
2. **Backend API REST (`FastAPI`) + Painel Web Interativo:** centraliza cadastro de ativos, histórico auditável de inspeções/avarias, motor de reservas com prevenção de conflitos e resumo gerencial de saúde do parque.
3. **Importador / Exportador CSV:** importa planilhas reais de controle de equipamentos (tolerando formatações de planilha) e exporta relatórios limpos em CSV/JSON prontos para gestão.

---

## 3. Escopo do MVP

### Entra no MVP (Obrigatório)
- [x] CLI coletor local de diagnóstico de máquina (`proati-collect`) com saída JSON e modo de envio HTTP para a API (`--api-url`)
- [x] API REST versionada (`/api/v1`) com FastAPI + Pydantic v2 + documentação interativa Swagger (`/docs`) e ReDoc (`/redoc`)
- [x] Persistência relacional via SQLAlchemy 2.0 com suporte transparente a **SQLite** (execução local sem setup) e **PostgreSQL** (via Docker Compose)
- [x] CRUD + filtros + paginação de **Equipamentos**
- [x] Registro de **Inspeções** (histórico append-only de avarias funcionais/visuais + atualização de status)
- [x] Gestão de **Reservas** com regras rígidas contra conflito de horário e equipamentos indisponíveis
- [x] **Importação CSV** tolerante a falhas + **Exportação CSV** compatível com Excel/Google Sheets
- [x] **Endpoint de Relatório/Resumo** (métricas por status, tipo e lista de alertas técnicos)
- [x] Suíte completa de **testes unitários e de integração** (`pytest`, cobertura ≥ 80%)
- [x] **Docker** (`Dockerfile` + `docker-compose.yml` com PostgreSQL 16) + **CI no GitHub Actions** (`ruff` + `pytest`)
- [x] `README.md` profissional (PT-BR com resumo executivo em EN), diagrama Mermaid e exemplos de uso

### Fora do MVP (Não Implementar Agora)
- Frontend web separado (React/Next.js)
- Sistema multi-tenant, RBAC complexo ou OAuth2/SSO
- Upload binário de fotos para S3 (usar apenas campo `photo_url` validado como URL opcional)
- Filas distribuídas (Celery/RabbitMQ/Kafka) ou Kubernetes

---

## 4. Stack Tecnológica & Versões

| Camada | Tecnologia | Motivo |
| :--- | :--- | :--- |
| Linguagem | **Python 3.12+** | Padrão atual de mercado, type hints modernos |
| API & Validação | **FastAPI** + **Pydantic v2** + **pydantic-settings** | Alta demanda em vagas Python, OpenAPI automático |
| ORM & Banco | **SQLAlchemy 2.0** (`Mapped`, `mapped_column`), **SQLite** (local/testes), **PostgreSQL 16** (Docker) + `psycopg[binary]` | Portabilidade local + realismo de produção |
| Migrações | **Alembic** *(opcional simples — ou `Base.metadata.create_all` no startup + 1 migração inicial)* | Preferir `Alembic` com migração inicial limpa; manter fallback simples nos testes |
| Coleta Local | **psutil**, **platform**, **socket**, **typer** (ou `argparse`) + **httpx** | Cross-platform Linux/Windows, fácil de testar com mocks |
| Dados / CSV | Módulo padrão `csv` (ou `pandas` apenas se simplificar) | Preferir `csv` nativo da stdlib para manter imagem Docker leve e rápida |
| Testes | **pytest**, **pytest-cov**, **httpx** (`TestClient`) | Testes rápidos, isolados em SQLite in-memory |
| Qualidade / CI | **ruff** (lint + format) + **GitHub Actions** | Padrão moderno Python em 2026 |
| Container | **Docker** + **Docker Compose** | Reprodutibilidade em 1 comando |

---

## 5. Arquitetura & Estrutura de Diretórios

Usar **Arquitetura em Camadas Limpa** (*Routes → Services → Repositories/Models*), mantendo regras de negócio 100% fora das rotas HTTP para facilitar testes unitários e manutenção.

```text
proati-asset-manager/
├── .github/
│   └── workflows/
│       └── ci.yml                    # Ruff lint/format + Pytest + Coverage
├── examples/
│   └── sample_inventory.csv          # Planilha fictícia anonimizada (formato real)
├── src/
│   └── proati/
│       ├── __init__.py
│       ├── main.py                   # App factory FastAPI, lifespan, exception handlers
│       ├── core/
│       │   ├── config.py             # Settings via pydantic-settings (.env)
│       │   ├── database.py           # Engine, SessionLocal, Base, get_db()
│       │   └── logging.py            # Configuração de logging estruturado
│       ├── models/
│       │   ├── __init__.py
│       │   ├── enums.py              # EquipmentStatus, ReservationStatus, mapeamento PT-BR
│       │   ├── equipment.py          # Model ORM Equipment
│       │   ├── inspection.py         # Model ORM Inspection
│       │   └── reservation.py        # Model ORM Reservation
│       ├── schemas/
│       │   ├── __init__.py
│       │   ├── equipment.py          # Schemas Pydantic (Create, Update, Collect, Read, Alerts)
│       │   ├── inspection.py         # Schemas Inspection
│       │   ├── reservation.py        # Schemas Reservation
│       │   └── report.py             # Schemas SummaryReport & CsvImportResult
│       ├── services/
│       │   ├── __init__.py
│       │   ├── equipment_service.py  # Regras de CRUD, upsert de coleta, health alerts
│       │   ├── inspection_service.py # Registro append-only + sync de status
│       │   ├── reservation_service.py# Validação de status bloqueante e conflito de datas
│       │   ├── csv_service.py        # Importação tolerante + exportação CSV
│       │   └── report_service.py     # Agregações e métricas de saúde do parque
│       ├── api/
│       │   ├── __init__.py
│       │   ├── deps.py               # Dependências FastAPI (DB session)
│       │   └── v1/
│       │       ├── __init__.py
│       │       ├── router.py         # Agregador de rotas /api/v1
│       │       ├── equipments.py
│       │       ├── inspections.py
│       │       ├── reservations.py
│       │       └── reports.py
│       └── collector/
│           ├── __init__.py
│           ├── hardware.py           # Coleta via psutil/platform/socket (testável)
│           └── cli.py                # CLI executável (JSON local ou POST na API)
├── tests/
│   ├── conftest.py                   # Fixtures: SQLite in-memory, TestClient, factories
│   ├── unit/
│   │   ├── test_collector.py
│   │   ├── test_csv_parser.py
│   │   └── test_health_alerts.py
│   └── integration/
│       ├── test_equipments_api.py
│       ├── test_inspections_api.py
│       ├── test_reservations_api.py
│       └── test_csv_and_reports_api.py
├── .env.example
├── .gitignore
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
└── README.md
```

---

## 6. Modelagem de Dados & Enums

### 6.1. Enums (`src/proati/models/enums.py`)

```python
class EquipmentStatus(str, Enum):
    PERFECT = "PERFECT"  # PT-BR: "Perfeito"
    RESTRICTED = "RESTRICTED"  # PT-BR: "Funciona com Restrições"
    NEEDS_FORMAT = "NEEDS_FORMAT"  # PT-BR: "Formatar"
    MAINTENANCE = "MAINTENANCE"  # PT-BR: "Em Manutenção"
    PENDING_DIAGNOSIS = "PENDING_DIAGNOSIS"  # PT-BR: "Diagnóstico Pendente"
    UNUSABLE = "UNUSABLE"  # PT-BR: "Inutilizado"


class ReservationStatus(str, Enum):
    ACTIVE = "ACTIVE"
    RETURNED = "RETURNED"
    CANCELLED = "CANCELLED"
```

**Status que bloqueiam novas reservas:**
`BLOCKED_FOR_RESERVATION = {EquipmentStatus.UNUSABLE, EquipmentStatus.NEEDS_FORMAT, EquipmentStatus.MAINTENANCE}`

### 6.2. Tabela `equipments`

| Campo | Tipo | Restrições / Observações |
| :--- | :--- | :--- |
| `id` | `Integer` | PK, autoincrement |
| `asset_tag` | `String(50)` | **UNIQUE, NOT NULL, INDEXED** (normalizado em `UPPER().strip()`, ex.: `17T`, `99`, `10T`) |
| `equipment_type` | `String(50)` | NOT NULL (ex.: `Notebook`, `Desktop`, `Projetor`; normaliza `"Note"` → `"Notebook"`) |
| `status` | `Enum(EquipmentStatus)` | NOT NULL, default `PENDING_DIAGNOSIS` |
| `hostname` | `String(120)` | Nullable |
| `os_name` | `String(120)` | Nullable (ex.: `Windows 11`, `Ubuntu 24.04`) |
| `cpu_model` | `String(160)` | Nullable |
| `cpu_cores` | `Integer` | Nullable |
| `ram_total_gb` | `Float` | Nullable |
| `disk_total_gb` | `Float` | Nullable |
| `disk_free_gb` | `Float` | Nullable |
| `battery_percent` | `Float` | Nullable (`None` em desktops/VMs sem bateria) |
| `battery_plugged` | `Boolean` | Nullable |
| `network_ok` | `Boolean` | Nullable |
| `ip_address` | `String(45)` | Nullable |
| `last_collected_at` | `DateTime(timezone=True)` | Nullable |
| `created_at` | `DateTime(timezone=True)` | NOT NULL, default UTC now |
| `updated_at` | `DateTime(timezone=True)` | NOT NULL, auto-update UTC now |

### 6.3. Tabela `inspections`

| Campo | Tipo | Restrições / Observações |
| :--- | :--- | :--- |
| `id` | `Integer` | PK, autoincrement |
| `equipment_id` | `Integer` | FK → `equipments.id` (`ON DELETE CASCADE`), NOT NULL, INDEXED |
| `inspected_at` | `Date` | NOT NULL (default data atual) |
| `functional_issues` | `Text` | Nullable (avarias de software/hardware, ex.: *"Placa de rede intermitente"*) |
| `visual_issues` | `Text` | Nullable (avarias físicas, ex.: *"Riscos superficiais na tampa"*) |
| `status_snapshot` | `Enum(EquipmentStatus)` | NOT NULL (status registrado naquela inspeção) |
| `photo_url` | `String(500)` | Nullable |
| `inspector_name` | `String(100)` | Nullable |
| `notes` | `Text` | Nullable |
| `created_at` | `DateTime(timezone=True)` | NOT NULL, default UTC now |

### 6.4. Tabela `reservations`

| Campo | Tipo | Restrições / Observações |
| :--- | :--- | :--- |
| `id` | `Integer` | PK, autoincrement |
| `equipment_id` | `Integer` | FK → `equipments.id` (`ON DELETE CASCADE`), NOT NULL, INDEXED |
| `requester_name` | `String(120)` | NOT NULL (ex.: *"Prof.ª Ana"*) |
| `room_or_class` | `String(100)` | NOT NULL (ex.: *"Sala 04 / 2º Ano B"*) |
| `starts_at` | `DateTime(timezone=True)` | NOT NULL |
| `ends_at` | `DateTime(timezone=True)` | NOT NULL (`ends_at > starts_at`) |
| `status` | `Enum(ReservationStatus)` | NOT NULL, default `ACTIVE` |
| `notes` | `Text` | Nullable |
| `created_at` | `DateTime(timezone=True)` | NOT NULL, default UTC now |

---

## 7. Regras de Negócio Obrigatórias

- **RN-01 — Normalização de `asset_tag`:** Todo `asset_tag` recebido via API, CLI ou CSV deve passar por `.strip().upper()` antes de consultar/gravar. Tentar criar via `POST /equipments` um `asset_tag` já existente retorna **`409 Conflict`**.
- **RN-02 — Upsert Idempotente da Coleta (`POST /api/v1/equipments/collect`):**
  - Se `asset_tag` não existir, cria o equipamento com `status = PENDING_DIAGNOSIS` (ou o status informado, se válido) e preenche os campos de telemetria.
  - Se `asset_tag` já existir, atualiza **somente** os campos de hardware/SO/rede/bateria e `last_collected_at`, preservando o `status` manual definido pela equipe e todo o histórico de inspeções.
  - Calcula `health_alerts: list[str]` dinamicamente na resposta:
    - `LOW_DISK_SPACE`: se `disk_total_gb > 0` e `(disk_free_gb / disk_total_gb) < 0.15`
    - `LOW_BATTERY`: se `battery_percent is not None` e `battery_percent < 20` e `battery_plugged is False`
    - `NETWORK_UNAVAILABLE`: se `network_ok is False`
- **RN-03 — Inspeções Append-Only:** Registrar uma nova inspeção nunca apaga inspeções anteriores. Se a inspeção informar `status_snapshot`, o campo `Equipment.status` é atualizado atomicamente na mesma transação.
- **RN-04 — Bloqueio de Reserva por Status do Equipamento:** Não é permitido criar reserva se o equipamento estiver em `UNUSABLE`, `NEEDS_FORMAT` ou `MAINTENANCE`. Retornar **`409 Conflict`** com `code: "EQUIPMENT_UNAVAILABLE"` e mensagem clara indicando o status atual.
- **RN-05 — Prevenção de Conflito de Horário em Reservas:**
  - `ends_at` deve ser estritamente posterior a `starts_at` → caso contrário **`422 Unprocessable Entity`**.
  - Antes de salvar uma nova reserva `ACTIVE`, verificar se existe qualquer outra reserva com `status == ACTIVE` para o mesmo `equipment_id` tal que:
    `existing.starts_at < new.ends_at AND existing.ends_at > new.starts_at`
  - Se existir sobreposição → retornar **`409 Conflict`** com `code: "RESERVATION_CONFLICT"` e o ID/período da reserva conflitante.
  - Reservas adjacentes (ex.: uma termina às `10:00` e a próxima começa às `10:00`) **são permitidas**.
  - Reservas com status `RETURNED` ou `CANCELLED` **não bloqueiam** novos agendamentos.
- **RN-06 — Transições de Status de Reserva:**
  - `ACTIVE → RETURNED` (devolução) e `ACTIVE → CANCELLED` (cancelamento) são permitidas.
  - Tentar devolver/cancelar uma reserva já encerrada retorna **`409 Conflict`**.
- **RN-07 — Importação CSV Tolerante (Formato Real PROATI):**
  - Mapeia os cabeçalhos da planilha escolar (ignorando maiúsculas, acentos, quebras de linha no cabeçalho e espaços extras):
    - `Id` → `asset_tag`
    - `Tipo` → `equipment_type` (`"Note"` → `"Notebook"`)
    - `Avarias de Funcionamento (Software/Hardware)` → `functional_issues`
    - `Avarias Visuais (Físicas)` → `visual_issues`
    - `Status` → mapeado para `EquipmentStatus`:
      - `"perfeito"` → `PERFECT`
      - `"funciona com restrições"` / `"restricoes"` → `RESTRICTED`
      - `"formatar"` → `NEEDS_FORMAT`
      - `"em manutenção"` / `"manutencao"` → `MAINTENANCE`
      - `"inutilizado"` → `UNUSABLE`
      - Qualquer outro rótulo operacional (ex.: `"Prova Vunesp"`, vazio) → `PENDING_DIAGNOSIS` *(preservando o rótulo original em `inspection.notes` para não perder informação!)*
    - `Data inspeção` → aceita `DD/MM/YYYY` e `YYYY-MM-DD` (fallback para data atual se ausente, registrando aviso).
    - `Link das fotos` → `photo_url` (opcional).
  - Linhas sem `Id` válido são puladas e reportadas em `errors[]`, sem cancelar o restante da importação.
  - Se o equipamento já existir, atualiza tipo/status e adiciona nova inspeção apenas se ainda não existir inspeção idêntica na mesma data (`idempotência`).
- **RN-08 — Formato Padronizado de Erros:** Todas as exceções de domínio retornam JSON consistente:
  ```json
  {
    "error": {
      "code": "RESERVATION_CONFLICT",
      "message": "Equipment 17T already has an active reservation overlapping this period.",
      "details": {"conflicting_reservation_id": 4}
    }
  }
  ```

---

## 8. Contrato da API REST (`/api/v1`)

| Método | Rota | Descrição | Status Esperado |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | Healthcheck da API e conectividade com banco | `200` |
| `POST` | `/api/v1/equipments` | Cadastra equipamento manualmente | `201`, `409`, `422` |
| `POST` | `/api/v1/equipments/collect` | Upsert de equipamento via payload do coletor local | `200` / `201`, `422` |
| `GET` | `/api/v1/equipments` | Lista equipamentos com filtros (`status`, `equipment_type`, `search`, `has_alerts`, `limit`, `offset`) | `200` |
| `GET` | `/api/v1/equipments/{asset_tag}` | Detalhes do equipamento + `health_alerts` + últimas inspeções | `200`, `404` |
| `PATCH` | `/api/v1/equipments/{asset_tag}` | Atualiza `status` ou `equipment_type` | `200`, `404`, `422` |
| `DELETE` | `/api/v1/equipments/{asset_tag}` | Remove equipamento (e cascateia inspeções/reservas) | `204`, `404` |
| `POST` | `/api/v1/equipments/{asset_tag}/inspections` | Registra nova inspeção (atualizando status do ativo) | `201`, `404`, `422` |
| `GET` | `/api/v1/equipments/{asset_tag}/inspections` | Lista histórico completo de inspeções (mais recente primeiro) | `200`, `404` |
| `POST` | `/api/v1/reservations` | Cria reserva com validação de status e conflito de horário | `201`, `404`, `409`, `422` |
| `GET` | `/api/v1/reservations` | Lista reservas com filtros (`asset_tag`, `status`, `from_dt`, `to_dt`) | `200` |
| `POST` | `/api/v1/reservations/{id}/return` | Marca reserva `ACTIVE` como `RETURNED` | `200`, `404`, `409` |
| `POST` | `/api/v1/reservations/{id}/cancel` | Marca reserva `ACTIVE` como `CANCELLED` | `200`, `404`, `409` |
| `POST` | `/api/v1/reports/import-csv` | Upload multipart de arquivo `.csv` (retorna relatório de importação) | `200`, `400` |
| `GET` | `/api/v1/reports/export-csv` | Download de planilha `.csv` (opcional `?status=...`) | `200` (`text/csv`) |
| `GET` | `/api/v1/reports/summary` | Resumo gerencial: totais por status, por tipo, taxa de disponibilidade, ativos com alertas | `200` |

### Exemplo de Payload — `POST /api/v1/equipments/collect`
```json
{
  "asset_tag": "17T",
  "equipment_type": "Notebook",
  "hostname": "LAB-NOTE-17T",
  "os_name": "Windows 11 Education 23H2",
  "cpu_model": "Intel Core i5-1135G7",
  "cpu_cores": 8,
  "ram_total_gb": 8.0,
  "disk_total_gb": 238.5,
  "disk_free_gb": 19.2,
  "battery_percent": 14.0,
  "battery_plugged": false,
  "network_ok": true,
  "ip_address": "192.168.10.42"
}
```

### Exemplo de Resposta — `GET /api/v1/reports/summary`
```json
{
  "total_equipments": 25,
  "available_for_reservation": 18,
  "availability_rate_percent": 72.0,
  "by_status": {
    "PERFECT": 12,
    "RESTRICTED": 6,
    "NEEDS_FORMAT": 3,
    "MAINTENANCE": 1,
    "PENDING_DIAGNOSIS": 1,
    "UNUSABLE": 2
  },
  "by_type": {
    "Notebook": 22,
    "Desktop": 3
  },
  "active_reservations_now": 4,
  "equipments_with_alerts": [
    {"asset_tag": "17T", "alerts": ["LOW_DISK_SPACE", "LOW_BATTERY"]}
  ]
}
```

---

## 9. Especificação do Agente Coletor Local (CLI)

Definir entrypoint em `pyproject.toml`:
```toml
[project.scripts]
proati-collect = "proati.collector.cli:main"
```

### Comportamento da CLI
```bash
# Modo 1: Apenas coletar e exibir JSON formatado no terminal (dry-run / inspeção rápida)
proati-collect --asset-tag 17T --type Notebook

# Modo 2: Salvar diagnóstico em arquivo JSON local
proati-collect --asset-tag 17T --type Notebook --output ./diagnostico_17T.json

# Modo 3: Coletar e enviar direto para a API local rodando na escola
proati-collect --asset-tag 17T --type Notebook --api-url http://localhost:8000
```

### Regras de Robustez do Coletor (`src/proati/collector/hardware.py`)
- Usar `psutil.virtual_memory()`, `psutil.disk_usage("/")` (ou `C:\\` no Windows via `os.path.abspath(os.sep)`), `psutil.cpu_count(logical=True)`, `psutil.sensors_battery()` (tratar `None` ou `NotImplementedError` sem quebrar!).
- Verificação de rede (`network_ok`): testar conectividade via socket TCP com timeout curto (`1.5s`) para DNS público ou gateway local (ou fallback verificando interfaces `isup` não-loopback via `psutil.net_if_stats()`), nunca travando o script se estiver offline.
- Ao usar `--api-url`, usar `httpx.post(..., timeout=10.0)` e imprimir feedback claro de sucesso (incluindo eventuais `health_alerts` retornados pela API) ou erro amigável com código de saída != 0.

---

## 10. Estratégia de Testes, Docker & CI/CD

### 10.1. Suíte `pytest` Obrigatória
Configurar `tests/conftest.py` usando SQLite in-memory (`sqlite:///:memory:` com `StaticPool`) e override de `get_db` no `TestClient` para rodar a suíte inteira em < 3 segundos sem depender de banco externo.

**Casos mínimos obrigatórios:**
1. **Unitários (`tests/unit/`):**
   - Coletor com mocks de `psutil`: máquina com bateria, desktop sem bateria (`None`), falha de rede;
   - Cálculo de `health_alerts`: disco < 15%, disco OK, bateria baixa na tomada (não gera alerta) vs fora da tomada (gera alerta), rede off;
   - Parser CSV: cabeçalhos com acentos/quebras de linha, datas `DD/MM/YYYY` e `YYYY-MM-DD`, status `"Note"` → `"Notebook"`, status desconhecido `"Prova Vunesp"` → `PENDING_DIAGNOSIS` preservando nota, linhas inválidas sem `Id`.
2. **Integração (`tests/integration/`):**
   - `GET /health` retorna `200` com status `ok`;
   - CRUD completo de equipamentos + erro `409` em `asset_tag` duplicado (case-insensitive `17t` vs `17T`);
   - `POST /equipments/collect`: cria na 1ª chamada, atualiza telemetria na 2ª **sem sobrescrever** status manual (`UNUSABLE`);
   - Inspeções: cria 2 inspeções sequenciais, histórico retorna ambas em ordem decrescente e atualiza status atual do ativo;
   - Reservas:
     - Sucesso em equipamento `PERFECT` e `RESTRICTED`;
     - Bloqueio `409` em `UNUSABLE`, `NEEDS_FORMAT` e `MAINTENANCE`;
     - Bloqueio `409` em sobreposição parcial, total e contida de horários;
     - Sucesso em reservas adjacentes (`10:00–11:00` seguido de `11:00–12:00`);
     - Erro `422` quando `ends_at <= starts_at`;
     - Devolução (`return`) e cancelamento (`cancel`) liberam imediatamente o mesmo horário para nova reserva;
   - CSV roundtrip: `POST /reports/import-csv` usando `examples/sample_inventory.csv`, seguido de `GET /reports/summary` (conferindo contagens) e `GET /reports/export-csv` (conferindo linhas e cabeçalhos).

### 10.2. Docker & Docker Compose
- **`Dockerfile`:** base `python:3.12-slim`, instala dependências do `pyproject.toml`, roda com usuário não-root (`appuser`), expõe porta `8000`, `CMD ["uvicorn", "proati.main:app", "--host", "0.0.0.0", "--port", "8000"]`.
- **`docker-compose.yml`:**
  - `db`: `postgres:16-alpine` com volume persistente e `healthcheck` (`pg_isready`)
  - `api`: build local, `depends_on: db (condition: service_healthy)`, porta `8000:8000`, `DATABASE_URL` apontando para o Postgres.

### 10.3. GitHub Actions CI (`.github/workflows/ci.yml`)
Dispara em `push` e `pull_request` na `main`:
1. Setup Python 3.12
2. Instala projeto + dev dependencies (`pytest`, `pytest-cov`, `ruff`, `httpx`)
3. `ruff check .`
4. `ruff format --check .`
5. `pytest --cov=src/proati --cov-fail-under=80`

---

## 11. Dados Fictícios & Documentação (`README.md`)

### 11.1. Arquivo `examples/sample_inventory.csv` (100% Anonimizado)
```csv
Id,Tipo,Avarias de Funcionamento (Software/Hardware),Avarias Visuais (Físicas),Status,Data inspeção,Link das fotos
NB-01,Note,Provável falha na placa de rede Wi-Fi,Bom Estado,Inutilizado,10/06/2026,
NB-02,Note,Aparentemente OK,Bom Estado,Perfeito,10/06/2026,
NB-03,Note,Diagnóstico pendente,Webcam danificada e riscos superficiais,Prova Diagnóstica,10/06/2026,
NB-04,Note,Bateria não segura carga fora da tomada,Tecla solta,Funciona com Restrições,11/06/2026,
NB-05,Note,Sistema operacional corrompido,Bom Estado,Formatar,11/06/2026,
DSK-01,Desktop,Aparentemente OK,Gabinete com marcas de uso,Perfeito,12/06/2026,
```

### 11.2. Estrutura Obrigatória do `README.md`
Escrever em **Português (PT-BR)** com uma seção curta **"Overview (English)"** no final (valorizando o perfil bilíngue):
1. Título + badges (Python 3.12, FastAPI, Docker, CI status)
2. Problema real & Visão geral da solução
3. Diagrama de arquitetura em **Mermaid** (`CLI Coletor / Planilha CSV → FastAPI → Services → SQLAlchemy → SQLite/PostgreSQL`)
4. Funcionalidades principais e regras de negócio (destacando prevenção de conflito de reservas e alertas automáticos)
5. **Como rodar em 3 comandos** (Local com SQLite **e** com `docker compose up --build`)
6. Exemplos práticos (`proati-collect`, `curl` de importação CSV, reserva e `/reports/summary`)
7. Como rodar testes e lint (`pytest`, `ruff`)
8. **Decisões Técnicas** (por que FastAPI, camadas isoladas, suporte dual SQLite/Postgres, importação idempotente — excelente cola para entrevistas!)

---

## 12. Plano de Execução em 5 Marcos (Checklist)

- [x] **Marco 1 — Fundação & Coletor Local:** criar `pyproject.toml`, `.gitignore`, `.env.example`, estrutura `src/proati/`, `collector/hardware.py`, `collector/cli.py` e `tests/unit/test_collector.py` passando.
- [x] **Marco 2 — Banco de Dados, Equipamentos & Inspeções:** implementar `core/`, `models/`, `schemas/`, `equipment_service.py`, `inspection_service.py`, rotas `/health`, `/equipments` (incluindo `/collect`), `/inspections` e testes de integração correspondentes.
- [x] **Marco 3 — Motor de Reservas:** implementar `reservation_service.py`, rotas `/reservations` (criar, listar, devolver, cancelar) com todas as validações de status bloqueante e conflito de horário + testes completos de casos de borda.
- [x] **Marco 4 — CSV Import/Export & Relatórios:** implementar `csv_service.py`, `report_service.py`, rotas `/reports/*`, arquivo `examples/sample_inventory.csv` e testes unitários + integração de roundtrip.
- [x] **Marco 5 — Docker, CI/CD & README:** criar `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `README.md`, rodar `ruff check`, `ruff format --check` e `pytest --cov=src/proati --cov-fail-under=80` garantindo 100% verde.
