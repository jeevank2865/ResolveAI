"""Inference for a persisted sklearn decision tree with exact empirical-interventional SHAP."""
from functools import lru_cache
from itertools import combinations
from math import factorial, isfinite
from pathlib import Path
from statistics import median
import json

ROOT = Path(__file__).resolve().parent
WINDOW = 24
NAMES = ("local_deviation", "one_step_change", "four_sample_shift", "range_position")


def features(history, observation):
    """Features use strictly earlier readings as the reference window."""
    baseline = median(history)
    mad = median(abs(x - baseline) for x in history)
    spread = max(1.4826 * mad, abs(baseline) * .001, .000001)
    span = max(max(history) - min(history), spread)
    return [min(100., abs(observation - baseline) / spread),
            min(100., abs(observation - history[-1]) / spread),
            min(100., abs(median([*history[-3:], observation]) - baseline) / spread),
            min(100., abs(observation - baseline) / span)]


@lru_cache(maxsize=2)
def _read_model(modified):
    return json.loads((ROOT / 'models/active.json').read_text())


def predict(model, row):
    tree = model['tree']
    node = 0
    while tree['left'][node] >= 0:
        left = row[tree['feature'][node]] <= tree['threshold'][node]
        node = tree['left' if left else 'right'][node]
    return tree['positive_fraction'][node]


def explain(model, row):
    """Exact Shapley values of the empirical interventional coalition game."""
    dimensions = len(row)
    reference = model['background']
    game = {}
    for mask in range(1 << dimensions):
        scores = [predict(model, [row[i] if mask & (1 << i) else b[i]
                                  for i in range(dimensions)]) for b in reference]
        game[mask] = sum(scores) / len(scores)
    values = {}
    for i, name in enumerate(NAMES):
        others = [k for k in range(dimensions) if k != i]
        total = 0.
        for n in range(dimensions):
            weight = factorial(n) * factorial(dimensions - n - 1) / factorial(dimensions)
            for subset in combinations(others, n):
                mask = sum(1 << j for j in subset)
                total += weight * (game[mask | (1 << i)] - game[mask])
        values[name] = total
    return game[0], values


def analyze(values):
    if any(isinstance(v, bool) or not isinstance(v, (float, int)) or not isfinite(v) for v in values):
        raise ValueError('All readings must be finite numbers')
    if len(values) < WINDOW + 1:
        return dict(status='insufficient_history', required=WINDOW + 1, available=len(values),
                    score=None, anomaly=None, contributions={}, threshold=None)
    path = ROOT / 'models/active.json'
    if not path.exists():
        return dict(status='model_unavailable', score=None, anomaly=None, contributions={},threshold=None)
    model = _read_model(path.stat().st_mtime_ns)
    row = features(values[-WINDOW-1:-1], values[-1])
    score = predict(model, row)
    base, contributions = explain(model, row)
    return dict(status='ok', method='NAB decision tree', version=model['version'],
                score=score, threshold=model['threshold'], anomaly=score >= model['threshold'],
                features=dict(zip(NAMES, row)), contributions=contributions, base_value=base,
                window_size=WINDOW, observed=values[-1], reference_median=median(values[-WINDOW-1:-1]),
                score_definition='Training leaf class fraction with balanced weights; uncalibrated.',
                attribution_method='Exact interventional SHAP on training-background rows')
