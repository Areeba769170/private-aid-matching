"""Additive secret sharing over the integers modulo 2^16.

A "protected template" in this project is one of two shares. Each share alone is
uniformly random, whatever the template was, so it cannot be reversed: there is
nothing in it to reverse. Only both shares together give the template.
"""
import os

import numpy as np

RING = np.uint16


def random_ring(shape):
    """Uniform ring elements from the operating system's secure generator."""
    count = int(np.prod(shape))
    return np.frombuffer(os.urandom(2 * count), dtype=RING).reshape(shape).copy()


def random_bits(shape):
    count = int(np.prod(shape))
    raw = np.frombuffer(os.urandom((count + 7) // 8), dtype=np.uint8)
    return np.unpackbits(raw, count=count).reshape(shape)


def share(values):
    """Split values into two shares. Run on the capture device, which then
    deletes the template and sends one share to each organisation."""
    mask = random_ring(values.shape)
    return values.astype(RING) - mask, mask


def reconstruct(share_0, share_1):
    return share_0 + share_1


def refresh(channel, party, my_share):
    """Re-randomise stored shares without changing the hidden template.

    A thief who steals one organisation's share before a refresh and the other's
    after it learns nothing: the two no longer fit together. Both sides must
    delete the old share and the random value afterwards.
    """
    if party == 0:
        r = random_ring(my_share.shape)
        channel.send(r)
        return my_share + r
    return my_share - channel.recv(RING, my_share.shape)
