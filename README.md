# ResolveAI

> An explainable incident-investigation workspace that turns telemetry, logs, runbooks and verified fixes into an evidence-backed resolution.

<p align="center"><img src="frontend/logo.svg" alt="ResolveAI logo" width="96" /></p>
<p align="center"><strong>Detect → Investigate → Explain → Review → Resolve</strong></p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2563eb.svg" alt="MIT License"></a>
  <a href="docs/SETUP.md"><img src="https://img.shields.io/badge/setup-local%20first-0f766e.svg" alt="Local setup"></a>
  <a href="docs/API.md"><img src="https://img.shields.io/badge/API-REST-7c3aed.svg" alt="REST API"></a>
  <a href="docs/INTERVIEW_PREPARATION.md"><img src="https://img.shields.io/badge/interview-guide-included-f59e0b.svg" alt="Interview guide"></a>
</p>

## Product overview

ResolveAI is a portfolio-grade incident response platform for engineers who need more than an alert and a text box. It combines telemetry ingestion, incident timelines, lightweight anomaly detection, explainable feature attribution, hybrid RAG over runbooks and postmortems, cited evidence, human review, and reusable verified fixes.

The system keeps **prediction**, **evidence** and **human approval** separate. A model suggests what changed, RAG retrieves why it might matter, and a reviewer makes the final operational decision.

## Why it matters

During an outage, engineers jump between dashboards, logs, deployment history, runbooks and chat. ResolveAI puts those signals in one case-oriented workflow:

1. What changed?
2. Which services and signals are affected?
3. What evidence supports the hypothesis?
4. What fix is safe to record?
5. Can the next engineer find this resolution?

## Screens and experience

| Area | Purpose |
|---|---|
| Landing and demo | Explore a precomputed incident without an account |
| Cases | Browse incidents, severity and status |
| Timeline | Correlate deployment events, metrics and logs |
| Investigation | Review evidence IDs, excerpts, timing and uncertainty |
| Knowledge | Store verified fixes and retrieve them later |
| What-if simulator | Test scenarios without changing infrastructure |
| Evaluation lab | Compare keyword, vector, hybrid and reranked retrieval |

The UI is dependency-light: the main workspace is served as responsive HTML, CSS and browser JavaScript by the Python application.

## Architecture

```mermaid
flowchart TB
    User["Engineer / reviewer"] --> UI["Browser workspace"]
    Telemetry["SDKs + OTLP + source connectors"] --> API["ResolveAI project API"]
    UI --> API
    API --> Store["SQLite project store"]
    API --> Detect["Anomaly detection + attribution"]
    API --> RAG["Investigation / RAG pipeline"]
    RAG --> Retrieve["Sparse + dense + hybrid retrieval"]
    Retrieve --> Evidence["Cited evidence + uncertainty"]
    Evidence --> Review["Human review / remediation decision"]
    Review --> Store
    API --> MCP["Read-only MCP tools"]
    API --> Optional["Optional FastAPI + Spring review service"]
```

### Investigation flow

```mermaid
sequenceDiagram
    participant E as Engineer
    participant W as Workspace
    participant A as API
    participant M as ML
    participant R as RAG
    participant H as Reviewer
    E->>W: Open incident
    W->>A: Request timeline and signals
    A->>M: Score metric/log window
    M-->>A: Anomaly score + attribution
    A->>R: Retrieve runbooks and fixes
    R-->>A: Ranked passages with citations
    A-->>W: Hypothesis, evidence and uncertainty
    E->>H: Submit remediation decision
    H-->>A: Approve, reject or request evidence
    A-->>W: Record verified resolution
```

### Evidence boundary

```mermaid
flowchart LR
    Signals["Metrics / logs / deploys"] --> Model["Model signal"]
    Model --> Hypothesis["Investigation hypothesis"]
    Runbooks["Runbooks / postmortems"] --> Retrieval["RAG retrieval"]
    Retrieval --> Citations["Cited evidence"]
    Hypothesis --> Reviewer["Human reviewer"]
    Citations --> Reviewer
    Reviewer --> Resolution["Verified resolution record"]
```

## Core workflow

1. **Ingest** telemetry, logs, deployment events or a simulator scenario.
2. **Detect** unusual windows using the portable local model.
3. **Correlate** the signal with service, deployment and timeline context.
4. **Retrieve** operational knowledge with sparse, dense and hybrid ranking.
5. **Explain** the result with feature attribution, source excerpts and uncertainty.
6. **Review** the proposed mitigation with an explicit human decision.
7. **Resolve** the incident and save the verified fix as reusable knowledge.

## Technology stack

| Layer | Technologies |
|---|---|
| Web UI | HTML, CSS, browser JavaScript, responsive DOM components |
| Core service | Python 3.10+, standard-library HTTP server, SQLite |
| ML | Portable anomaly model, feature attribution and evaluation adapters |
| RAG | Document extraction, sparse retrieval, optional dense cache, reranking and provider adapters |
| Integrations | OTLP trace adapter, read-only source sync, Java/Python/Node SDK examples |
| Optional services | FastAPI worker and Spring Boot review service |
| Quality | Python tests, browser test, JS syntax check and retrieval evaluation |
| Delivery | Docker, Docker Compose, Make targets and GitHub Actions |

## Repository map

    ResolveAI/
    ├── frontend/          # Landing page and investigation workspace
    ├── backend/           # API routes, storage, detection and tools
    ├── ml/                # Dataset registry, training, inference and evaluation
    ├── rag/               # Ingestion, retrieval, ranking and providers
    ├── integrations/      # OTLP and read-only source connectors
    ├── sdk/               # Java, Python and Node ingestion examples
    ├── scripts/           # Bootstrap, demo export, indexing and MCP transport
    ├── tests/             # Application, advanced and browser tests
    ├── docs/              # Architecture, API, setup, ML, RAG and interview guides
    ├── Dockerfile         # Lightweight application image
    └── docker-compose.yml # Local container workflow

## Run locally

### Prerequisites

- Python 3.10 or newer
- Git
- Optional: Docker and Docker Compose
- Optional: Node.js for browser tests

### Quick start

    git clone https://github.com/jeevank2865/ResolveAI.git
    cd ResolveAI
    python3 -m scripts.bootstrap

Open http://127.0.0.1:8765, then choose **Explore the demo**. The demo works without external API keys. Stop the server with Ctrl+C.

### Common commands

    make setup       # Validate inputs and initialise the local database
    make dev         # Start the application
    make test        # Run Python regression tests
    make build       # Compile Python and check JavaScript syntax
    make evaluate    # Run retrieval evaluation
    make datasets    # Verify or download supported Loghub samples
    make train       # Retrain with requirements-training.txt
    make index       # Build the optional dense index
    docker compose up --build

See [docs/SETUP.md](docs/SETUP.md) and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## API and integrations

The service exposes health, session, workspace, ingestion, investigation, analysis, evaluation and read-only tool routes. The full contract is in [docs/API.md](docs/API.md).

    curl http://127.0.0.1:8765/api/health

    curl -X POST http://127.0.0.1:8765/api/analyze \
      -H 'Content-Type: application/json' \
      -d '{"values":[10,11,10,12,80,82]}'

Additional integrations include an OTLP adapter at /v1/traces, SDK examples in the sdk directory, a read-only MCP transport in scripts/mcp_server.py, and optional hosted/local provider configuration.

## Evaluation snapshot

| Experiment | Result | Meaning |
|---|---:|---|
| NAB window-membership decision tree | Macro F1 0.506, ROC AUC 0.536 | Transparent temporal anomaly baseline |
| BGL message-only logistic regression | Macro F1 0.910, alert F1 0.829 | Strong on repeated templates; generalisation needs care |
| Hybrid retrieval | Recall@3 1.000, MRR 0.958 | Developer-authored runbook benchmark; production data needs separate validation |

These scores are documented with split definitions, thresholds, confusion matrices and limitations. They are engineering evaluation results, not a claim of production causality.

## Security and design principles

- project-scoped access and session handling;
- read-only MCP tools by default;
- explicit human approval before recording remediation;
- no automatic infrastructure mutation from model output;
- source citations and uncertainty shown with investigations;
- local/offline demo path for reproducible evaluation.

See [SECURITY.md](SECURITY.md) and [docs/SECURITY.md](docs/SECURITY.md).

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Setup](docs/SETUP.md)
- [API reference](docs/API.md)
- [RAG pipeline](docs/RAG_PIPELINE.md)
- [Machine learning](docs/MACHINE_LEARNING.md)
- [Explainable AI](docs/EXPLAINABLE_AI.md)
- [Datasets and provenance](docs/DATASETS.md)
- [Evaluation](docs/EVALUATION.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Interview preparation](docs/INTERVIEW_PREPARATION.md)
- [Resume bullets](docs/RESUME_BULLETS.md)
- [Known limitations](KNOWN_LIMITATIONS.md)

## Interview-ready summary

> ResolveAI is a full-stack incident investigation platform. It ingests operational signals, detects anomalous windows, retrieves relevant runbooks with hybrid RAG, produces cited and explainable evidence, and routes remediation through human review. Model predictions, retrieved evidence and operational approval remain separate auditable steps.

## Roadmap

- calibrated and continuously evaluated anomaly models;
- richer OpenTelemetry metrics and traces;
- production vector-store adapters;
- role-based reviewer policies;
- incident-to-postmortem automation;
- deployment previews and managed cloud environments.

## License

ResolveAI is released under the [MIT License](LICENSE). Dataset attribution and upstream terms remain documented in [docs/DATASETS.md](docs/DATASETS.md).

