# ResolveAI

ResolveAI is an incident investigation platform for correlating telemetry, logs, runbooks, ML anomaly signals, RAG evidence, explainable findings and human-reviewed fixes.

## Start locally

```sh
python3 -m scripts.bootstrap
```

Open http://127.0.0.1:8765 and select **Explore the demo**.

## Architecture

Browser UI -> Project API -> SQLite project store, anomaly model and hybrid RAG investigation pipeline. Optional FastAPI and Spring Boot review services are included.

See the `docs/` directory for setup, architecture, API, datasets, evaluation and interview preparation.

License: MIT
