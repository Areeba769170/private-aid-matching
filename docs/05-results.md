# 05 — Results (Phase 3)

All data is synthetic. Raw numbers: [results.json](results.json). To repeat them:
`PYTHONPATH=src python benchmarks/run_benchmarks.py`.

Measured with two processes on one 2-core machine and **no network delay**. In every
run, the answer was identical to matching the raw templates directly.

## Cost of the full protocol (no trusted party)

| Records per side | Comparisons | Offline time | Offline traffic | Online time | Online traffic | Rounds |
|---|---|---|---|---|---|---|
| 10 | 100 | 4.5 s | 24 MB | 6 ms | 0.17 MB | 15 |
| 20 | 400 | 6.2 s | 74 MB | 7 ms | 0.34 MB | 17 |
| 50 | 2,500 | 13.7 s | 383 MB | 14 ms | 0.87 MB | 19 |

## Online phase alone, at larger sizes

The triples here come from a simulated trusted dealer. That is **only acceptable for
timing**, because such a dealer could open every template.

| Records per side | Comparisons | Online time | Online traffic | Rounds |
|---|---|---|---|---|
| 100 | 10,000 | 0.06 s | 1.8 MB | 21 |
| 300 | 90,000 | 0.35 s | 6.8 MB | 25 |
| 1,000 | 1,000,000 | 3.35 s | 36.9 MB | 27 |

On a connection with 50 ms round-trip time, the 27 rounds would add about 1.4 s.

**The offline phase is the bottleneck.** Extrapolating the same method to 1,000 records per
side gives about 132 GB of traffic, which is not practical. See "What to improve" below.

## Error rates of the matching

These come from the biometric model, not from the cryptography.

| Threshold | False matches counted in 400 million pairs | False match rate (binomial model) | Missed matches |
|---|---|---|---|
| 0.28 | 0 | 6.7e-13 | 7.4% |
| 0.30 | 0 | 6.6e-11 | 4.5% |
| 0.32 | 2 | 4.0e-09 | 2.6% |
| 0.34 | 42 | 1.6e-07 | 1.4% |
| 0.36 | 1,658 | 4.0e-06 | 0.8% |
| 0.38 | 27,857 | 6.7e-05 | 0.4% |

- **False matches** follow published iris statistics (Daugman 2004: 249 degrees of freedom),
  and the counts agree with the model.
- **Missed matches** depend on an assumed noise level: an average distance of 18%
  between two captures of one person. This is a modelling choice, **not a field measurement**.

**Why the threshold must be strict.** Two lists of 10,000 people mean 100 million comparisons.
At 0.32 the model expects about 0.4 false matches in total. At 0.36 it expects about 401. For
a refugee, a false match can mean being refused aid, so a match should always be checked by a
person and never trigger an automatic refusal.

## What to improve, in order

1. **Offline cost:** a 12-bit ring instead of 16 (enough for distances up to 2,048), then homomorphic encryption or a
   silent (VOLE-based) generator for the matrix triple.
2. **Post-quantum base transfers,** because biometric data must stay secret for a lifetime.
3. **Real iris codes have masks and rotations.** Both are missing here, and both add comparisons.
4. **Malicious security.**
5. **Real public research data,** within its licence, to replace the noise assumption.
