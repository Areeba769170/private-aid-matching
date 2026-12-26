"""Measure error rates and cost. Writes docs/results.json.

    PYTHONPATH=src python benchmarks/run_benchmarks.py
"""
import json
import math
import os
import platform
from pathlib import Path

import numpy as np

from private_aid_matching.protocol import hamming, plaintext_match, private_match
from private_aid_matching.synthetic import (DEGREES_OF_FREEDOM, N_BITS, NOISE_MEAN, random_templates, recapture,
                                            two_organisations)

THRESHOLDS = [0.28, 0.30, 0.32, 0.34, 0.36, 0.38]


def binomial_tail(fraction, n=DEGREES_OF_FREEDOM):
    """Chance that two unrelated irises fall under the threshold, using the
    binomial(249, 1/2) model. An extrapolation, needed because the interesting
    rates are too small to count directly."""
    return sum(math.comb(n, k) for k in range(math.floor(fraction * n) + 1)) / 2 ** n


def accuracy(rng, people=20000, block=2000, genuine=200000):
    x, y = random_templates(people, rng), random_templates(people, rng)
    limits = [int(t * N_BITS) for t in THRESHOLDS]
    false = np.zeros(len(limits), dtype=np.int64)
    for i in range(0, people, block):
        d = hamming(x[i:i + block], y)
        false += [(d <= limit).sum() for limit in limits]
    missed = np.zeros(len(limits), dtype=np.int64)
    for i in range(0, genuine, 20000):
        base = random_templates(20000, rng)
        d = (base ^ recapture(base, rng)).sum(1)
        missed += [(d > limit).sum() for limit in limits]
    return {"impostor_pairs": people ** 2, "genuine_pairs": genuine, "noise_mean_assumed": NOISE_MEAN,
            "rows": [{"threshold": t, "false_matches_counted": int(f), "false_match_rate_model": binomial_tail(t),
                      "missed_match_rate": float(m / genuine)} for t, f, m in zip(THRESHOLDS, false, missed)]}


def cost(rng, sizes, trusted_dealer):
    rows = []
    for n in sizes:
        a, b, *_ = two_organisations(n, n, n // 5, rng)
        got_a, got_b, c = private_match(a, b, trusted_dealer=trusted_dealer)
        want_a, want_b = plaintext_match(a, b)
        assert (got_a == want_a).all() and (got_b == want_b).all()
        rows.append({"records_per_side": n, "comparisons": n * n, **c})
        print(rows[-1], flush=True)
    return rows


def main():
    rng = np.random.default_rng(2026)
    results = {"machine": {"python": platform.python_version(), "cpu_cores": os.cpu_count(),
                           "note": "two processes on one machine, no network delay"},
               "full_protocol": cost(rng, [10, 20, 50], False),
               "online_only_dealer": cost(rng, [100, 300, 1000], True)}
    results["accuracy"] = accuracy(rng)
    for row in results["accuracy"]["rows"]:
        print(row)
    path = Path(__file__).resolve().parents[1] / "docs" / "results.json"
    path.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
