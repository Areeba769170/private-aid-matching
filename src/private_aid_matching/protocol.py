"""The whole flow, from two lists of shares to two private answers."""
import time

import numpy as np

from . import triples
from .channel import run_two_parties
from .matching import count_ands, match
from .sharing import share

THRESHOLD_FRACTION = 0.32


def _party(channel, party, a_share, b_share, threshold, dealt):
    started = time.perf_counter()
    if dealt is None:
        (n_a, bits), (n_b, _) = a_share.shape, b_share.shape
        dealt = triples.generate(channel, party, n_a, n_b, bits, count_ands(n_a, n_b))
    offline = {"seconds": time.perf_counter() - started, "bytes": channel.bytes_sent}
    channel.rounds, started = 0, time.perf_counter()
    answer = match(channel, party, a_share, b_share, threshold, *dealt)
    return answer, {"offline_seconds": offline["seconds"], "offline_bytes": offline["bytes"],
                    "online_seconds": time.perf_counter() - started,
                    "online_bytes": channel.bytes_sent - offline["bytes"],
                    "online_rounds": channel.rounds}


def private_match(templates_a, templates_b, threshold=None, trusted_dealer=False):
    """Simulate enrolment and run both organisations as separate processes.

    Returns (answer_a, answer_b, costs). `trusted_dealer=True` is for timing the
    online phase only; see triples.dealer.
    """
    n_bits = templates_a.shape[1]
    threshold = int(THRESHOLD_FRACTION * n_bits) if threshold is None else threshold
    a, b = share(templates_a), share(templates_b)
    dealt = (None, None)
    if trusted_dealer:
        n_a, n_b = len(templates_a), len(templates_b)
        dealt = triples.dealer(n_a, n_b, n_bits, count_ands(n_a, n_b))
    results = run_two_parties(_party, (a[0], b[0], threshold, dealt[0]), (a[1], b[1], threshold, dealt[1]))
    (answer_a, cost_a), (answer_b, cost_b) = (r[0] for r in results)
    costs = {"offline_seconds": max(cost_a["offline_seconds"], cost_b["offline_seconds"]),
             "online_seconds": max(cost_a["online_seconds"], cost_b["online_seconds"]),
             "offline_bytes": cost_a["offline_bytes"] + cost_b["offline_bytes"],
             "online_bytes": cost_a["online_bytes"] + cost_b["online_bytes"],
             "online_rounds": max(cost_a["online_rounds"], cost_b["online_rounds"])}
    return answer_a, answer_b, costs


def plaintext_match(templates_a, templates_b, threshold=None):
    """The insecure reference: what the protocol should compute."""
    n_bits = templates_a.shape[1]
    threshold = int(THRESHOLD_FRACTION * n_bits) if threshold is None else threshold
    close = hamming(templates_a, templates_b) <= threshold
    return close.any(1), close.any(0)


def hamming(x, y):
    x, y = x.astype(np.float32), y.astype(np.float32)
    return np.rint(x.sum(1)[:, None] + y.sum(1)[None, :] - 2 * (x @ y.T)).astype(np.int64)
