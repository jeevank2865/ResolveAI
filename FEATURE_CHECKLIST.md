# Feature status

| Area | Status | Evidence or boundary |
|---|---|---|
| Accounts, private projects, login/logout, scoped retrieval, rotation, redaction | Implemented and verified | HTTP and cross-project regression tests |
| Dashboard, timelines, case search, filters, upload forms, theme, search shortcut, JSON/CSV export | Implemented but unverified visually | JavaScript syntax checked; browser journey blocked |
| Model training, persistence, evaluation, exact feature contributions, live detection | Implemented and verified | NAB and BGL reports, exported-model parity and end-to-end threshold test |
| NAB and six Loghub samples, source digests, cache validation | Implemented and verified | 11 validated files |
| RCAEval ranking adapter | Implemented but unverified on live data | No upstream telemetry retrieved here |
| Sparse, MiniLM and hybrid retrieval, comparison and benchmark | Implemented and verified | 12-query reports for sparse and dense configurations |
| Verified resolution memory and cited investigation stages | Implemented and verified | Signup through resolution and retrieval tested |
| Original runbooks, text ingestion, quote validation | Implemented and verified | Extraction and retrieval unit tests, import API |
| Local/hosted provider adapters | Implemented but requires credentials or local model | Extraction path verified. No live generation validated |
| Project review records, optional Spring Boot service | Implemented and verified in isolation | Java 21 H2 and local API tests. Service-to-service TCP pending |
| Optional FastAPI worker | Implemented and verified in isolation | In-process ASGI authorization and inference checks |
| HTTP ingestion, SSE revision events, key rotation, read-only tool API | Implemented and verified | API tests |
| MCP stdio transport, OTLP JSON trace conversion, Java/Python/Node examples | Implemented, partial verification | OTLP conversion and client compilation checked. No live external MCP client |
| GitHub, Slack, Jira, Grafana, Prometheus, CloudWatch connectors | Implemented but requires external access | CLI adapters, GitHub response contract tested; live sync unverified |
| Five simulations and portable read-only demo export | Implemented and verified at data level | Six export cases, including one real series |
| Local setup and Docker configuration | Setup verified; Docker runtime blocked | Compose validates, daemon unavailable |
| Full requested enterprise stack and all 19 pages | Incomplete | See KNOWN_LIMITATIONS.md |
