"""Command line demos:  python -m private_aid_matching.cli demo | breach"""
import argparse

import numpy as np

from .protocol import THRESHOLD_FRACTION, hamming, plaintext_match, private_match
from .sharing import share
from .synthetic import N_BITS, random_templates, recapture, two_organisations


def demo(args):
    rng = np.random.default_rng(args.seed)
    a, b, truth_a, truth_b = two_organisations(args.a, args.b, args.shared, rng)
    print(f"Organisation A registered {args.a} synthetic people, B registered {args.b}. {args.shared} are in both.")
    print("Templates are split into two random shares at capture. Running the protocol in two processes...")
    got_a, got_b, cost = private_match(a, b)
    want_a, want_b = plaintext_match(a, b)
    print(f"\n  A learns that these of its own records are also with B: {np.flatnonzero(got_a).tolist()}")
    print(f"  B learns that these of its own records are also with A: {np.flatnonzero(got_b).tolist()}")
    same = (got_a == want_a).all() and (got_b == want_b).all()
    print(f"\n  Same answer as matching the raw templates: {'yes' if same else 'NO'}")
    print(f"  Shared people found: {(got_a & truth_a).sum()} of {args.shared}.  False matches: {(got_a & ~truth_a).sum()}")
    print(f"  Offline phase: {cost['offline_seconds']:.1f} s, {cost['offline_bytes'] / 1e6:.0f} MB (no biometric data involved)")
    print(f"  Online phase:  {cost['online_seconds'] * 1000:.0f} ms, {cost['online_bytes'] / 1e6:.2f} MB, {cost['online_rounds']} rounds")


def breach(args):
    """What can a thief who already has a fresh scan of someone do with a stolen database?"""
    rng = np.random.default_rng(args.seed)
    people = random_templates(args.a, rng)
    stolen_share, _ = share(people)
    scan = recapture(people, rng)
    limit = THRESHOLD_FRACTION * N_BITS
    raw = hamming(scan, people)
    lowest_bits = hamming(scan, (stolen_share & 1).astype(np.uint8))
    own = np.arange(args.a)
    print(f"A thief steals one organisation's database of {args.a} synthetic people, and has a new scan of each.\n")
    print(f"  Raw templates stolen:  {(raw[own, own] <= limit).sum()} of {args.a} people identified")
    print(f"  One share stolen:      {(lowest_bits[own, own] <= limit).sum()} of {args.a} people identified "
          f"(average distance {lowest_bits[own, own].mean() / N_BITS:.3f}, a coin flip gives 0.500)")
    print("\nThe demo tries one obvious attack. The real argument is that a share is uniformly random: docs/04.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["demo", "breach"])
    parser.add_argument("--a", type=int, default=12, help="records at organisation A")
    parser.add_argument("--b", type=int, default=10, help="records at organisation B")
    parser.add_argument("--shared", type=int, default=4)
    parser.add_argument("--seed", type=int, default=1, help="seed for the synthetic people only")
    args = parser.parse_args()
    (demo if args.command == "demo" else breach)(args)


if __name__ == "__main__":
    main()
