"""Validate and materialize versioned inputs from official public repositories."""
import csv
import hashlib
import json
import os
import re
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERIES = {'temperature': 'realKnownCause/machine_temperature_system_failure.csv',
          'cpu': 'realAWSCloudwatch/ec2_cpu_utilization_5f5533.csv'}


def digest(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def fetch(mode='quick'):
    sources = json.loads((ROOT/'sources.json').read_text())
    for s in sources:
        if mode == 'quick' and s['local'].startswith('loghub/') and s['local'].split('/')[-1] not in ('BGL.log','README-upstream.md'):
            continue
        path = ROOT/'data'/s['local']
        if path.exists() and digest(path.read_bytes()) == s['git_blob']:
            print('Verified cache', s['local'])
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix+'.part')
        # A pinned blob digest rejects source drift and corrupted resumptions.
        url = 'https://raw.githubusercontent.com/'+s['repo']+'/HEAD/'+s['path']
        for attempt in range(3):
            try:
                start = temp.stat().st_size if temp.exists() else 0
                req = urllib.request.Request(url, headers={'Range':f'bytes={start}-'} if start else {})
                with urllib.request.urlopen(req,timeout=30) as response:
                    resume = response.status == 206 and start > 0
                    if resume and not response.headers.get('Content-Range','').startswith(f'bytes {start}-'):
                        raise ValueError('Invalid resume range')
                    with temp.open('ab' if resume else 'wb') as output:
                        while chunk := response.read(65536):
                            output.write(chunk)
                            print(f'{s["local"]}: {output.tell()} bytes',flush=True)
                if digest(temp.read_bytes()) != s['git_blob']:
                    temp.unlink()
                    raise ValueError('Source changed or checksum mismatch: '+s['local'])
                os.replace(temp,path)
                break
            except (OSError, ValueError):
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)


def series(name):
    rows = {}
    from math import isfinite
    with (ROOT/f'data/nab/{name}.csv').open() as stream:
        for r in csv.DictReader(stream):
            stamp = datetime.fromisoformat(r['timestamp'])
            v = float(r['value'])
            if not isfinite(v):
                raise ValueError('Nonfinite measurement')
            rows.setdefault(stamp, set()).add(v)
    from statistics import median
    return sorted((stamp, median(values)) for stamp, values in rows.items())


def windows(name):
    labels = json.loads((ROOT/'data/nab/windows.json').read_text())
    return [(datetime.fromisoformat(a),datetime.fromisoformat(b)) for a,b in labels[SERIES[name]]]


def redact(text):
    text = re.sub(r'(?i)(password|token|secret|api[_-]?key)(\s*[=:]\s*)\S+', r'\1\2[redacted]', text)
    text = re.sub(r'\b[^\s@]+@[^\s@]+\.[^\s@]+\b','[email]',text)
    return re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b','[ip]',text)


def parse_bgl():
    with (ROOT/'data/loghub/BGL.log').open() as f:
        for line in f:
            fields=line.strip().split(maxsplit=9)
            if len(fields)!=10:
                raise ValueError('Invalid BGL record')
            yield int(fields[1]), int(fields[0]!='-'), redact(fields[-1])


def summarize():
    sources=json.loads((ROOT/'sources.json').read_text())
    summary=[]
    for src in sources:
        path=ROOT/'data'/src['local']
        if not path.exists():
            continue
        data=path.read_bytes()
        if digest(data)!=src['git_blob']:
            raise ValueError('Checksum mismatch: '+src['local'])
        rows=None
        if path.suffix=='.csv':
            rows=len(series(path.stem))
        elif path.suffix=='.log':
            rows=len(data.splitlines())
        summary.append({**src,'bytes':len(data),'rows':rows,'sha256':hashlib.sha256(data).hexdigest()})
    return summary
