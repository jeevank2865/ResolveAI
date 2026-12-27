"""Derive only edges supported by parent and child spans in the same trace."""
import re
_PATTERN=re.compile(r' · trace (\S+) span (\S+) parent (\S+)$')

def edges(records):
    spans={}
    for record in records:
        if record["kind"]!="trace": continue
        m=_PATTERN.search(record["message"])
        if m: spans[m[1],m[2]]=(m[3],record["service"],record["id"])
    links={}
    for (trace,_),(parent,service,child_id) in spans.items():
        source=spans.get((trace,parent))
        if source and source[1]!=service:
            links.setdefault((source[1],service),[]).append(child_id)
    return [{"source":s,"target":t,"evidence_ids":ids} for (s,t),ids in sorted(links.items())]
