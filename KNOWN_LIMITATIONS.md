# Known limitations

- This is a local-first portfolio implementation. Python and SQLite own core application data. The UI uses browser JavaScript. Spring Boot and FastAPI are optional services. The specified Next.js/Spring-primary/PostgreSQL-pgvector architecture, Redis, Neo4j, worker queues and distributed agent checkpoints are incomplete.
- Password recovery, OAuth, organization roles, team memberships, session management UI, extensive retention settings and interactive integration administration remain incomplete.
- Providers are implemented; model streaming, complete conversation management, hosted generation evaluation, LangGraph, Langfuse, MLflow and comprehensive provider fallback routing remain incomplete. No live provider result or token cost was measured.
- Dependency visualization currently supports service-linked records. Cross-service trace propagation, complete what-if dashboards, citation entailment testing and RAGAS evaluation remain incomplete.
- The lightweight classifier scored 0.139 recall on labeled NAB points. Use it as a demonstrable baseline. Root-cause candidates are heuristic. No benchmark accuracy is claimed for them.
- Only NAB and Loghub quick/standard samples are validated locally. The full RCAEval suite, OpenTelemetry Demo deployment and broad public documentation corpus were not downloaded or evaluated.
- Desktop/mobile browser E2E, screenshots, public deployment, live Docker, direct production connector tests, high-load benchmarks, multi-instance concurrency and cloud provisioning remain unverified. The executor cannot bind TCP ports; the desktop Docker daemon is unavailable; file navigation in the managed browser was blocked.
