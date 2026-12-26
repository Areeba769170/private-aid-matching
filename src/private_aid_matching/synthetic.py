"""Synthetic iris-like binary templates. No real biometric data, ever.

Model
-----
A template is 2048 bits. Bits of a real iris code are correlated, so two codes
from different eyes behave like about 249 independent coin flips, not 2048
(Daugman 2004). We reproduce that with a two-state Markov chain along the code:
each bit equals its neighbour with probability STAY. What must match the
published numbers is the *difference* of two codes. XORing two chains with
neighbour correlation r gives a chain with correlation r^2, so the template
chain uses the square root of the correlation we want in the difference.

A second capture of the same person flips some bits. The flip rate varies per
capture, and flips are correlated too, because dirt or eyelids damage
neighbouring bits together. NOISE_* are ASSUMPTIONS of this model, not
measurements. They decide the missed-match rate, so treat that rate as
"what this model gives", not as a field result. NOISE_MEAN is the average
distance between two captures of the same person.
"""
import numpy as np

N_BITS = 2048
DEGREES_OF_FREEDOM = 249
_ratio = N_BITS / DEGREES_OF_FREEDOM
_rho = (_ratio - 1) / (_ratio + 1)  # neighbour correlation of the difference of two codes
STAY = (1 + _rho ** 0.5) / 2

NOISE_MEAN = 0.18
NOISE_CONCENTRATION = 40.0


def random_templates(count, rng, n_bits=N_BITS):
    """`count` unrelated people, one template each (uint8 array of 0/1)."""
    first = rng.integers(0, 2, size=(count, 1), dtype=np.uint8)
    change = (rng.random((count, n_bits - 1)) > STAY).astype(np.uint8)
    return np.bitwise_xor.accumulate(np.hstack([first, change]), axis=1)


def recapture(templates, rng, mean=NOISE_MEAN, concentration=NOISE_CONCENTRATION):
    """A new, noisy capture of the same people."""
    count, n_bits = templates.shape
    rate = rng.beta(mean * concentration, (1 - mean) * concentration, size=count)
    # Two-state chain with stationary flip probability `rate` and correlation _rho.
    flips = np.empty((count, n_bits), dtype=np.uint8)
    state = rng.random(count) < rate
    flips[:, 0] = state
    for i in range(1, n_bits):
        state = rng.random(count) < np.where(state, rate + _rho * (1 - rate), rate * (1 - _rho))
        flips[:, i] = state
    return templates ^ flips


def two_organisations(n_a, n_b, n_shared, rng):
    """Two registration lists that share `n_shared` people, in random order.

    Returns (templates_a, templates_b, truth_a, truth_b), where truth_x[i] says
    whether record i of that organisation is really a shared person.
    """
    if n_shared > min(n_a, n_b):
        raise ValueError("n_shared cannot exceed either list")
    people = random_templates(n_a + n_b - n_shared, rng)
    a = people[:n_a]  # A's capture is the reference, so NOISE_MEAN is the distance between captures
    b = recapture(np.vstack([people[:n_shared], people[n_a:]]), rng)
    order_a, order_b = rng.permutation(n_a), rng.permutation(n_b)
    return a[order_a], b[order_b], order_a < n_shared, order_b < n_shared
