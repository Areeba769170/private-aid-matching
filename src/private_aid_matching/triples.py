"""Offline phase: correlated randomness made by the two parties themselves.

Nothing here depends on the biometric data, so it can run overnight.

  * One matrix Beaver triple: random U, V and shares of U * V^T (mod 2^16).
  * Many AND triples: random bits a, b and shares of a AND b.
"""
from dataclasses import dataclass

import numpy as np

from .ot import OTReceiver, OTSender
from .sharing import RING, random_bits, random_ring

RING_BITS = 16
_CHUNK_BYTES = 24_000_000


@dataclass
class MatrixTriple:
    u: np.ndarray  # share of U, shape (n_a, bits)
    v: np.ndarray  # share of V, shape (n_b, bits)
    w: np.ndarray  # share of U V^T, shape (n_a, n_b)


class AndTriples:
    """A pool of single-use bit triples."""

    def __init__(self, a, b, c):
        self.a, self.b, self.c, self.used = a, b, c, 0

    def take(self, count):
        start, self.used = self.used, self.used + count
        if self.used > len(self.a):
            raise RuntimeError("ran out of AND triples (each may be used once)")
        return (x[start:self.used] for x in (self.a, self.b, self.c))


def _product_as_receiver(ot, channel, u, n_b):
    """My u times the peer's v^T, one OT per bit of u (Gilboa 1999)."""
    n_a, bits = u.shape
    choice = ((u.reshape(-1, 1) >> np.arange(RING_BITS, dtype=RING)) & 1).astype(np.uint8).reshape(-1)
    result = np.zeros((n_a, n_b), dtype=RING)
    for start, end in _chunks(len(choice), n_b):
        c = choice[start:end]
        pad = ot.pads(c, 2 * n_b).view(RING)
        y = channel.recv(RING, (end - start, n_b))
        _add_to_rows(result, start, bits * RING_BITS, pad + y * c[:, None])
    return result


def _product_as_sender(ot, channel, v, n_a):
    n_b, bits = v.shape
    result = np.zeros((n_a, n_b), dtype=RING)
    for start, end in _chunks(n_a * bits * RING_BITS, n_b):
        index = np.arange(start, end)
        column, power = (index // RING_BITS) % bits, (index % RING_BITS).astype(RING)
        pad_0, pad_1 = (p.view(RING) for p in ot.pads(end - start, 2 * n_b))
        channel.send(pad_0 + (v[:, column].T << power[:, None]) - pad_1)
        _add_to_rows(result, start, bits * RING_BITS, RING(0) - pad_0)
    return result


def _add_to_rows(result, start, per_row, values):
    """Transfers come row by row, per_row of them each. Add each block to its row."""
    position, end = start, start + len(values)
    while position < end:
        row = position // per_row
        stop = min(end, (row + 1) * per_row)
        result[row] += values[position - start:stop - start].sum(0, dtype=RING)
        position = stop


def _chunks(total, n_b):
    step = max(8, min(1 << 17, _CHUNK_BYTES // (2 * n_b)) // 8 * 8)
    return [(i, min(i + step, total)) for i in range(0, total, step)]


def generate(channel, party, n_a, n_b, bits, n_ands):
    """Make all triples with oblivious transfer. No trusted third party."""
    if party == 0:
        receiver, sender = OTReceiver(channel), OTSender(channel)
    else:
        sender, receiver = OTSender(channel), OTReceiver(channel)

    u, v = random_ring((n_a, bits)), random_ring((n_b, bits))
    a, b = random_bits(n_ands + -n_ands % 8), random_bits(n_ands + -n_ands % 8)

    def receive():
        cross = _product_as_receiver(receiver, channel, u, n_b)
        pad = receiver.pads(a, 1)[:, 0] & 1
        y = np.unpackbits(channel.recv(np.uint8, (len(a) // 8,)))
        return cross, pad ^ (y & a)

    def send():
        cross = _product_as_sender(sender, channel, v, n_a)
        pad_0, pad_1 = (p[:, 0] & 1 for p in sender.pads(len(b), 1))
        channel.send(np.packbits(pad_0 ^ b ^ pad_1))
        return cross, pad_0

    if party == 0:
        (w1, c1), (w2, c2) = receive(), send()
    else:
        (w1, c1), (w2, c2) = send(), receive()
    return MatrixTriple(u, v, u @ v.T + w1 + w2), AndTriples(a, b, (a & b) ^ c1 ^ c2)


def dealer(n_a, n_b, bits, n_ands):
    """BENCHMARKS AND TESTS ONLY: a trusted dealer hands out the triples.

    A dealer who remembers these can open every template, so this must never be
    used in a deployment. It exists to time the online phase on its own.
    """
    u, v = [random_ring((n_a, bits)) for _ in "01"], [random_ring((n_b, bits)) for _ in "01"]
    w0 = random_ring((n_a, n_b))
    w1 = (u[0] + u[1]) @ (v[0] + v[1]).T - w0
    a, b = [random_bits(n_ands) for _ in "01"], [random_bits(n_ands) for _ in "01"]
    c0 = random_bits(n_ands)
    c1 = ((a[0] ^ a[1]) & (b[0] ^ b[1])) ^ c0
    return [(MatrixTriple(u[0], v[0], w0), AndTriples(a[0], b[0], c0)),
            (MatrixTriple(u[1], v[1], w1), AndTriples(a[1], b[1], c1))]
