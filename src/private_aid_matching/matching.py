"""Online phase: which of my people does the other organisation also have?

Both parties hold one share of every template in both lists, and end with:
  party 0 (organisation A): one bit per record of A,  "B has this person too"
  party 1 (organisation B): one bit per record of B,  "A has this person too"
and nothing else. They do not learn distances, which record matched which, or
how many records matched.

For bits x and y,  x XOR y = x + y - 2xy,  so the Hamming distance is
    sum(a) + sum(b) - 2 * <a, b>
The sums are free on additive shares. All inner products come from one matrix
multiplication with one Beaver triple.
"""
import numpy as np

from .sharing import RING
from .triples import RING_BITS


def _distances(channel, party, a, b, triple):
    masked = channel.swap(np.concatenate([(a - triple.u).ravel(), (b - triple.v).ravel()]))
    e = masked[:a.size].reshape(a.shape) + a - triple.u
    f = masked[a.size:].reshape(b.shape) + b - triple.v
    product = e @ triple.v.T + triple.u @ f.T + triple.w
    if party == 0:
        product = product + e @ f.T
    return a.sum(1, dtype=RING)[:, None] + b.sum(1, dtype=RING)[None, :] - product - product


def make_and(channel, party, pool):
    """AND of XOR-shared bits, using one Beaver triple per AND and one round per call."""
    def and_(x, y):
        shape, x, y = x.shape, x.ravel(), y.ravel()
        a, b, c = pool.take(len(x))
        mine = np.packbits(np.concatenate([x ^ a, y ^ b]))
        opened = np.unpackbits(mine ^ channel.swap(mine), count=2 * len(x))
        d, e = opened[:len(x)], opened[len(x):]
        z = c ^ (d & b) ^ (e & a)
        return (z ^ (d & e) if party == 0 else z).reshape(shape)
    return and_


def sign_bit(and_, party, share):
    """XOR shares of the top bit of (share_0 + share_1) mod 2^16.

    The top bit of a sum is the XOR of the two top bits and the carry that
    arrives there. The carry comes from a tree of generate/propagate pairs, so
    it needs 5 rounds instead of 15.
    """
    bits = [((share >> k) & 1).astype(np.uint8) for k in range(RING_BITS)]
    zero = np.zeros_like(bits[0])
    low = np.stack(bits[:-1])
    zeros = np.zeros_like(low)
    # My own bits are my share of my input; my share of the peer's input is 0.
    generate = and_(low, zeros) if party == 0 else and_(zeros, low)
    pairs = [(generate[k], low[k]) for k in range(RING_BITS - 1)]
    while len(pairs) > 1:
        jobs = []
        for i in range(0, len(pairs) - 1, 2):
            (g_low, p_low), (g_high, p_high) = pairs[i], pairs[i + 1]
            jobs.append((p_high, g_low))
            if i > 0:  # nothing ever flows into the lowest group
                jobs.append((p_high, p_low))
        done = iter(and_(np.stack([x for x, _ in jobs]), np.stack([y for _, y in jobs])))
        merged = []
        for i in range(0, len(pairs) - 1, 2):
            g = pairs[i + 1][0] ^ next(done)
            merged.append((g, next(done) if i > 0 else zero))
        pairs = merged + ([pairs[-1]] if len(pairs) % 2 else [])
    return bits[-1] ^ pairs[0][0]


def or_along_rows(and_, matrix):
    """OR of every row of an XOR-shared bit matrix, in log2(columns) rounds."""
    while matrix.shape[1] > 1:
        half = matrix.shape[1] // 2
        x, y, rest = matrix[:, :half], matrix[:, half:2 * half], matrix[:, 2 * half:]
        matrix = np.hstack([x ^ y ^ and_(x, y), rest])
    return matrix[:, 0]


def count_ands(n_a, n_b):
    """How many AND triples one run uses. Found by walking the circuit itself."""
    total = 0

    def counting(x, y):
        nonlocal total
        total += x.size
        return np.zeros_like(x)

    sign_bit(counting, 0, np.zeros(1, dtype=RING))
    total *= n_a * n_b
    or_along_rows(counting, np.zeros((n_a, n_b), dtype=np.uint8))
    or_along_rows(counting, np.zeros((n_b, n_a), dtype=np.uint8))
    return total


def match(channel, party, a_share, b_share, threshold, matrix_triple, and_triples):
    """Run the online phase. Returns this party's own answer, one bit per record."""
    n_bits = a_share.shape[1]
    if not 0 <= threshold < n_bits <= 1 << (RING_BITS - 2):
        raise ValueError("threshold or template length out of range")
    and_ = make_and(channel, party, and_triples)
    distance = _distances(channel, party, a_share, b_share, matrix_triple)
    if party == 0:  # distance - threshold - 1 is negative exactly for a match
        distance = distance - RING(threshold + 1)
    is_match = sign_bit(and_, party, distance)
    rows, columns = or_along_rows(and_, is_match), or_along_rows(and_, is_match.T)
    if party == 0:  # each side reveals only the answer the other is allowed to see
        channel.send(np.packbits(columns))
        theirs, mine = channel.recv(np.uint8, ((len(rows) + 7) // 8,)), rows
    else:
        theirs = channel.recv(np.uint8, ((len(columns) + 7) // 8,))
        channel.send(np.packbits(rows))
        mine = columns
    return (mine ^ np.unpackbits(theirs, count=len(mine))).astype(bool)
