"""Original in-project runbooks. Questions in the evaluation file are kept separately."""

RUNBOOKS = {
    "db-pool": ("Database connection pool exhaustion", "When clients report a database connection timeout, inspect active and idle connections, the pool limit, queue wait time and query duration. Compare pool saturation with request concurrency. Check for connections held across network calls. Review database availability and network reachability before changing the pool limit."),
    "http-latency": ("Investigating API latency", "For slow requests or increased API latency, compare p50 and p95 response times for the affected endpoint. Use a trace to locate the slowest span. Compare dependency timing with queue depth and request throughput. Check whether latency began before or after a deployment."),
    "memory": ("Memory pressure and process restarts", "For rising memory consumption, out-of-memory kills or repeated container restarts, plot resident memory against the configured container limit. Compare restart timestamps with memory pressure. Inspect heap profiles and garbage collection under comparable load. Confirm the exit reason before attributing a crash to a leak."),
    "service-down": ("Checking service availability", "For unavailable services, refused connections or failed health checks, inspect readiness and process status. Check the endpoint from an authorized monitoring location. Compare upstream errors with downstream availability. Confirm whether all replicas or only a subset are affected."),
    "deploy": ("Investigating a deployment regression", "For an error spike or HTTP 500 responses following a rollout, find the first failing request and compare it with deployment time. Compare error rates between old and new revisions under similar traffic. Inspect changes to configuration, dependencies and database migrations. Review rollback compatibility and request approval before reverting a release."),
    "queue": ("Queue backlog and consumer lag", "For increasing queue depth, delayed jobs or consumer lag, compare producer throughput with consumer throughput. Check retry rates, poison messages and downstream dependency latency. Review worker capacity and processing duration before increasing concurrency."),
    "disk": ("Disk pressure and write failures", "For disk space exhaustion, no space left on device errors or failed writes, inspect free bytes and inode availability for the affected volume. Compare growth by directory with retention settings. Review a backup and retention policy before removing data."),
    "rate-limit": ("Upstream quota and throttling", "For HTTP 429 responses or upstream throttling, check rate limit headers, request volume and per-client quotas. Inspect retry-after values and confirm clients use backoff. Determine whether the quota is global or restricted to a project before requesting a limit change."),
}

def documents():
    return [{"id": "runbook-" + key, "title": title, "text": text,
             "source": "ResolveAI original operational runbook"} for key, (title, text) in RUNBOOKS.items()]
