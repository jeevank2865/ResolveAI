"""Bounded investigation over an explicitly authorized snapshot."""
import os
import re
import time
from collections import defaultdict
from .ingestion import redact
from .providers import ProviderError, generate
from .retrieval import corpus, search

def verify_findings(findings, citations):
    by_id = {p["id"]:p for p in citations}
    verified = []
    for finding in findings[:8]:
        if not isinstance(finding, dict):
            continue
        cid, quote = finding.get("citation"), finding.get("quote")
        if isinstance(cid,str) and cid in by_id and isinstance(quote,str) and 8 <= len(quote.strip()) <= 1150 and quote.strip() in by_id[cid]["excerpt"]:
            verified.append(f'{quote.strip()} [{cid}]')
    return list(dict.fromkeys(verified))

def investigate(question, records, documents, *, mode="hybrid", provider=None):
    start = time.perf_counter()
    if not isinstance(question, str) or not question.strip() or len(question)>4000:
        raise ValueError("Question must be 1–4,000 characters")
    question = redact(question.strip())
    passages = corpus(records, documents)
    steps = []
    def event(agent, finding, status="complete"):
        steps.append(dict(agent=agent,status=status,finding=finding))
    event("Supervisor","Routed the request to telemetry and knowledge retrieval.")
    telemetry = [p for p in passages if p["kind"]!="document"]
    knowledge = [p for p in passages if p["kind"]=="document"]
    logs = sum(p["kind"]=="log" for p in telemetry)
    metrics = sum(p["kind"]=="metric" for p in telemetry)
    event("Log analysis", f"{logs} log records in the authorized snapshot.")
    event("Monitoring", f"{metrics} metric observations in the snapshot.")
    # Reserve evidence slots for both direct observations and reference material.
    selected = search(question, telemetry, mode, 5) + search(question, knowledge, mode, 3)
    citations = [dict(p, id=f"E{i}") for i,p in enumerate(selected,1)]
    event("Retrieval",f"Retrieved {len(citations)} passages from {len(passages)} candidates.")
    services = defaultdict(list)
    for p in citations:
        if p["kind"]!="document" and p["service"]:
            services[p["service"]].append(p)
    abnormal = re.compile(r"\b(?:error|fail(?:ed|ure)?|timeout|oom|unavailable|5\d\d|exception|refused|critical)\b",re.I)
    hypotheses = []
    for service, hits in services.items():
        direct = [p for p in hits if abnormal.search(p["excerpt"])]
        if direct:
            hypotheses.append(dict(service=service,reason=f"{len(direct)} relevant observations contain a failure signal.",
                                   evidence_ids=[p["id"] for p in direct],verification=f"Compare {service} telemetry with upstream and downstream signals at the same timestamps."))
    hypotheses.sort(key=lambda h:-len(h["evidence_ids"]))
    event("Root cause analysis",f"Ranked {len(hypotheses)} affected-service candidates by cited failure signals.")
    uncertainties = ["A matching symptom identifies a candidate for investigation. Independent evidence is needed to confirm causation."] if hypotheses else ["No service-level root cause is established by the retrieved evidence."]
    if not metrics:
        uncertainties.append("No metric observations were supplied for correlation.")
    if not any(p["kind"]=="trace" for p in telemetry):
        uncertainties.append("No distributed trace was supplied.")
    from .runbooks import RUNBOOKS
    original_runbooks = set(RUNBOOKS.values())
    recommendations = []
    for p in citations:
        if p["kind"]=="document" and (p["title"],p["excerpt"]) in original_runbooks:
            recommendations.append(f'Review “{p["title"]}” and verify its prerequisites. [{p["id"]}]')
    requested = provider or os.getenv("RESOLVEAI_LLM_PROVIDER","offline")
    effective = "offline"
    usage = {"input_tokens":0,"output_tokens":0,"estimated_usd":0,"model":"extractive"}
    findings = []
    if requested not in ("offline","extractive","local-extractive") and citations:
        try:
            generated, measured = generate(requested,question,citations)
            usage = measured
            findings = verify_findings(generated["findings"],citations)
            if findings:
                effective = requested
            else:
                uncertainties.append("The configured model returned no citation-verifiable excerpts. The answer uses local evidence extraction.")
        except ProviderError as exc:
            uncertainties.append(str(exc) + ". The answer uses local evidence extraction.")
    if not findings:
        findings=[f'{p["excerpt"]} [{p["id"]}]' for p in citations[:6]]
    event("Verification",f"{len(findings)} cited excerpts checked against the retrieved snapshot.")
    event("Remediation",f"Linked {len(recommendations)} matching runbooks for human review.")
    title = ("Evidence from this investigation" if findings else "Insufficient evidence to answer this question.")
    paragraphs = [title, *findings]
    if hypotheses:
        paragraphs.append("Candidate to investigate: "+hypotheses[0]["service"]+" "+ " ".join(f"[{cid}]" for cid in hypotheses[0]["evidence_ids"]))
    event("Report generation","Assembled findings, reference material and unresolved questions.")
    return {"answer":"\n\n".join(paragraphs),"citations":citations,"hypotheses":hypotheses,"steps":steps,
            "recommendations":recommendations,"uncertainties":uncertainties,"provider":effective,"requested_provider":requested,
            "usage":usage,"latency_ms":round((time.perf_counter()-start)*1000,3),"retrieval_mode":mode}
