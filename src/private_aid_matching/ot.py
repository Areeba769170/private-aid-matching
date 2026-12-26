"""Oblivious transfer (OT), secure against honest-but-curious parties.

OT in one sentence: the sender has two messages, the receiver picks one, the
sender does not learn which, and the receiver learns nothing about the other.

  * 128 "base" OTs with public-key cryptography (Chou and Orlandi 2015) in the
    2048-bit MODP group of RFC 3526.
  * Then millions of cheap OTs from those 128 using only AES and hashing
    (Ishai, Kilian, Nissim, Petrank 2003, "IKNP").
"""
import hashlib
import secrets

import numpy as np
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .sharing import random_bits

KAPPA = 128  # computational security parameter

# RFC 3526, group 14. p is a safe prime, and 2 generates the subgroup of order q.
P = int(
    "FFFFFFFFFFFFFFFFC90FDAA22168C234C4C6628B80DC1CD129024E088A67CC74020BBEA63B139B22514A08798E3404DD"
    "EF9519B3CD3A431B302B0A6DF25F14374FE1356D6D51C245E485B576625E7EC6F44C42E9A637ED6B0BFF5CB6F406B7ED"
    "EE386BFB5A899FA5AE9F24117C4B1FE649286651ECE45B3DC2007CB8A163BF0598DA48361C55D39A69163FA8FD24CF5F"
    "83655D23DCA3AD961C62F356208552BB9ED529077096966D670C354E4ABC9804F1746C08CA18217C32905E462E36CE3B"
    "E39E772C180E86039B2783A2EC07A28FB5C55DF06F4C52C9DE2BCBF6955817183995497CEA956AE515D2261898FA0510"
    "15728E5A8AACAA68FFFFFFFFFFFFFFFF", 16)
Q = (P - 1) // 2
G = 2
_WIDTH = 256


def _to_array(numbers):
    return np.frombuffer(b"".join(x.to_bytes(_WIDTH, "big") for x in numbers), dtype=np.uint8)


def _to_numbers(array):
    raw = array.tobytes()
    return [int.from_bytes(raw[i:i + _WIDTH], "big") for i in range(0, len(raw), _WIDTH)]


def _secret_exponent():
    # 256-bit exponents are standard for this group (RFC 7919 asks for at least 225).
    return secrets.randbits(256) | 1 << 255


def _check_range(x):
    if not 1 < x < P - 1:
        raise ValueError("received a value outside the group")
    return x


def _check_group(x):
    """Full check. The receiver needs it: if the sender's value were outside the
    subgroup, the receiver's answers would show which choice bits are 1."""
    if pow(_check_range(x), Q, P) != 1:
        raise ValueError("received a value outside the group")
    return x


def _derive_key(index, a_pub, b_pub, shared):
    h = hashlib.sha256(b"private-aid-matching/base-ot/v1" + index.to_bytes(4, "big"))
    for value in (a_pub, b_pub, shared):
        h.update(value.to_bytes(_WIDTH, "big"))
    return h.digest()[:16]


def base_ot_send(channel, count=KAPPA):
    """Returns `count` pairs of random 16-byte keys."""
    a = _secret_exponent()
    a_pub = pow(G, a, P)
    channel.send(_to_array([a_pub]))
    b_pubs = [_check_range(x) for x in _to_numbers(channel.recv(np.uint8, (count * _WIDTH,)))]
    a_inverse = pow(a_pub, -1, P)
    return [(_derive_key(i, a_pub, b, pow(b, a, P)),
             _derive_key(i, a_pub, b, pow(b * a_inverse % P, a, P)))
            for i, b in enumerate(b_pubs)]


def base_ot_receive(channel, choices):
    """Returns one 16-byte key per choice bit."""
    a_pub = _check_group(_to_numbers(channel.recv(np.uint8, (_WIDTH,)))[0])
    secrets_b = [_secret_exponent() for _ in choices]
    b_pubs = [pow(G, b, P) * (a_pub if c else 1) % P for b, c in zip(secrets_b, choices)]
    channel.send(_to_array(b_pubs))
    return [_derive_key(i, a_pub, pub, pow(a_pub, b, P))
            for i, (b, pub) in enumerate(zip(secrets_b, b_pubs))]


def _stream(key):
    return Cipher(algorithms.AES(key), modes.CTR(bytes(16))).encryptor()


def _hash_rows(rows, first_index, out_bytes):
    """Hash each 16-byte row together with its unique index (breaks correlation)."""
    raw, shake = rows.tobytes(), hashlib.shake_128
    out = b"".join(
        shake((first_index + i).to_bytes(8, "big") + raw[16 * i:16 * i + 16]).digest(out_bytes)
        for i in range(len(rows)))
    return np.frombuffer(out, dtype=np.uint8).reshape(len(rows), out_bytes)


class OTSender:
    """Sender side of IKNP. Produces two random pads per transfer."""

    def __init__(self, channel):
        self.channel, self.count = channel, 0
        self.s = random_bits(KAPPA)
        self.streams = [_stream(k) for k in base_ot_receive(channel, self.s)]
        self.s_packed = np.packbits(self.s)

    def pads(self, m, out_bytes):
        if m % 8:
            raise ValueError("m must be a multiple of 8")
        u = self.channel.recv(np.uint8, (KAPPA, m // 8))
        zeros = bytes(m // 8)
        q = np.stack([np.frombuffer(st.update(zeros), dtype=np.uint8) for st in self.streams])
        q = q ^ (u * self.s[:, None])
        rows = np.packbits(np.unpackbits(q, axis=1).T, axis=1)
        first, self.count = self.count, self.count + m
        return _hash_rows(rows, first, out_bytes), _hash_rows(rows ^ self.s_packed, first, out_bytes)


class OTReceiver:
    """Receiver side of IKNP. Gets the pad that matches each choice bit."""

    def __init__(self, channel):
        self.channel, self.count = channel, 0
        self.streams = [(_stream(k0), _stream(k1)) for k0, k1 in base_ot_send(channel)]

    def pads(self, choices, out_bytes):
        m = len(choices)
        if m % 8:
            raise ValueError("number of choices must be a multiple of 8")
        zeros, packed = bytes(m // 8), np.packbits(choices)
        t = np.stack([np.frombuffer(s0.update(zeros), dtype=np.uint8) for s0, _ in self.streams])
        other = np.stack([np.frombuffer(s1.update(zeros), dtype=np.uint8) for _, s1 in self.streams])
        self.channel.send(t ^ other ^ packed)
        rows = np.packbits(np.unpackbits(t, axis=1).T, axis=1)
        first, self.count = self.count, self.count + m
        return _hash_rows(rows, first, out_bytes)
