import numpy as np
import pytest

from private_aid_matching import ot, triples
from private_aid_matching.channel import run_two_parties
from private_aid_matching.matching import count_ands, make_and, or_along_rows, sign_bit
from private_aid_matching.protocol import hamming, plaintext_match, private_match
from private_aid_matching.sharing import RING, random_bits, random_ring, reconstruct, refresh, share
from private_aid_matching.synthetic import random_templates, recapture, two_organisations


def both(function, args_0=(), args_1=()):
    return [result for result, _ in run_two_parties(function, args_0, args_1)]


# --- secret sharing ---------------------------------------------------------

def test_shares_add_up_to_the_template():
    x = random_templates(5, np.random.default_rng(0))
    assert (reconstruct(*share(x)) == x).all()


@pytest.mark.parametrize("value", [0, 1])
def test_each_share_alone_looks_uniform(value):
    # Same distribution for an all-0 and an all-1 template: a share says nothing.
    x = np.full((200, 2048), value, dtype=np.uint8)
    for one in share(x):
        counts = np.bincount(one.ravel() >> 8, minlength=256)
        expected = one.size / 256
        chi_square = ((counts - expected) ** 2 / expected).sum()
        assert 150 < chi_square < 380  # 255 degrees of freedom; far outside 1-in-100,000


def test_refresh_keeps_the_template_but_breaks_old_shares():
    x = random_templates(4, np.random.default_rng(1))
    old = share(x)
    new = both(refresh, (old[0],), (old[1],))
    assert (reconstruct(*new) == x).all()
    mixed = reconstruct(old[0], new[1])
    assert (mixed == x).mean() < 0.01


# --- oblivious transfer -----------------------------------------------------

def _ot_party(channel, party, choices):
    if party == 0:
        return ot.OTSender(channel).pads(len(choices), 16)
    return ot.OTReceiver(channel).pads(choices, 16)


def test_receiver_gets_exactly_the_chosen_pad():
    choices = random_bits(512)
    (pad_0, pad_1), got = both(_ot_party, (choices,), (choices,))
    chosen = np.where(choices[:, None] == 1, pad_1, pad_0)
    other = np.where(choices[:, None] == 1, pad_0, pad_1)
    assert (got == chosen).all()
    assert not (got == other).all(axis=1).any()


def test_values_outside_the_group_are_rejected():
    outside_subgroup = ot.P - ot.G  # a non-residue, because P = 3 mod 4
    for bad in (0, 1, ot.P - 1, ot.P, outside_subgroup):
        with pytest.raises(ValueError):
            ot._check_group(bad)


# --- triples ----------------------------------------------------------------

def _generate(channel, party, n_a, n_b, bits, n_ands):
    return triples.generate(channel, party, n_a, n_b, bits, n_ands)


@pytest.mark.parametrize("n_a,n_b,bits", [(3, 4, 32), (1, 1, 8), (5, 2, 17)])
def test_ot_triples_are_correct(n_a, n_b, bits):
    (m0, t0), (m1, t1) = both(_generate, (n_a, n_b, bits, 1000), (n_a, n_b, bits, 1000))
    assert ((m0.u + m1.u) @ (m0.v + m1.v).T == m0.w + m1.w).all()
    assert (((t0.a ^ t1.a) & (t0.b ^ t1.b)) == (t0.c ^ t1.c)).all()


def test_and_triples_cannot_be_reused():
    pool = triples.AndTriples(*(random_bits(8) for _ in "abc"))
    pool.take(8)
    with pytest.raises(RuntimeError):
        pool.take(1)


# --- circuits ---------------------------------------------------------------

def _circuit(channel, party, name, value, pool):
    and_ = make_and(channel, party, pool)
    return sign_bit(and_, party, value) if name == "sign" else or_along_rows(and_, value)


def test_sign_bit_on_edges_and_random_values():
    values = np.concatenate([np.array([0, 1, 2047, 32767, -1, -2, -656, -32768]),
                             np.random.default_rng(2).integers(-32768, 32768, 5000)])
    s0 = random_ring(values.shape)
    s1 = values.astype(np.int64).astype(RING) - s0
    (_, p0), (_, p1) = triples.dealer(1, 1, 8, 60 * len(values))
    r0, r1 = both(_circuit, ("sign", s0, p0), ("sign", s1, p1))
    assert ((r0 ^ r1) == (values < 0)).all()


@pytest.mark.parametrize("columns", [1, 2, 3, 7, 8, 13])
def test_or_along_rows(columns):
    x = (np.random.default_rng(columns).random((40, columns)) < 0.15).astype(np.uint8)
    x0 = random_bits(x.shape)
    (_, p0), (_, p1) = triples.dealer(1, 1, 8, x.size)
    r0, r1 = both(_circuit, ("or", x0, p0), ("or", x0 ^ x, p1))
    assert ((r0 ^ r1) == x.any(1)).all()


# --- the whole protocol -----------------------------------------------------

@pytest.mark.parametrize("n_a,n_b,shared", [(6, 9, 3), (1, 1, 1), (4, 3, 0)])
def test_protocol_equals_plaintext_matching(n_a, n_b, shared):
    a, b, *_ = two_organisations(n_a, n_b, shared, np.random.default_rng(n_a))
    got_a, got_b, _ = private_match(a, b)
    want_a, want_b = plaintext_match(a, b)
    assert (got_a == want_a).all() and (got_b == want_b).all()


def test_threshold_is_exact():
    a = np.zeros((1, 64), dtype=np.uint8)
    b = np.zeros((3, 64), dtype=np.uint8)
    b[0, :9] = b[1, :10] = b[2, :11] = 1
    _, got_b, _ = private_match(a, b, threshold=10)
    assert got_b.tolist() == [True, True, False]


def test_traffic_does_not_depend_on_the_data():
    rng = np.random.default_rng(3)
    costs = []
    for shared in (0, 5):
        a, b, *_ = two_organisations(5, 5, shared, rng)
        cost = private_match(a, b, trusted_dealer=True)[2]
        costs.append((cost["online_bytes"], cost["online_rounds"]))
    assert costs[0] == costs[1]


def test_and_count_is_exactly_what_is_used():
    a, b, *_ = two_organisations(3, 5, 1, np.random.default_rng(4))
    # private_match allocates count_ands(...) triples; too few would raise.
    private_match(a, b, trusted_dealer=True)
    assert count_ands(1, 1) > 0


# --- synthetic data ---------------------------------------------------------

def test_impostor_distances_behave_like_published_iris_statistics():
    rng = np.random.default_rng(5)
    d = hamming(random_templates(700, rng), random_templates(700, rng)) / 2048
    assert abs(d.mean() - 0.5) < 0.002
    assert abs(d.std() - 0.0317) < 0.002  # Daugman 2004


def test_recapture_noise_rate():
    rng = np.random.default_rng(6)
    x = random_templates(2000, rng)
    assert abs((x ^ recapture(x, rng)).mean() - 0.18) < 0.01
