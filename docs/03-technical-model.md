# 03 — Technical Model (Phase 2)

This document answers the four open questions from the journal and fixes exactly
what the protocol computes.

## The four questions, answered

| Question | Decision |
|---|---|
| What is a "protected template"? | One of two additive secret shares. Each share alone is uniformly random. |
| What does "close enough" mean? | Hamming distance over 2048-bit iris-like codes, with a fixed threshold (32% of bits by default). |
| Which private-computation technique? | Secure two-party computation on secret shares, with Beaver triples made by oblivious transfer. |
| Who learns the result, and what leaks? | Each organisation learns one bit per *own* record. List sizes, template length and threshold are public. |

## Why secret shares, and not a "cancelable" template?

A common idea is to transform a biometric with a secret key so it can still be
matched. But then one organisation holds both the key and the transformed
template, so a break-in may expose something close to the original.

With secret sharing, the capture device picks a random mask `r`, gives
`x - r` to one organisation and `r` to the other, and deletes `x`. A thief who
steals one database holds random numbers that are independent of every person in
it. This does not rest on a hardness assumption.

The price: both organisations hold a share of both lists, and **if both are
compromised at the same time, the templates are exposed**. `refresh` limits this.
It re-randomises both shares, so shares stolen before and after a refresh do not
fit together.

## The exact functionality

- **Public:** `n_a`, `n_b`, template length `L`, threshold `t`.
- **Private input:** each party's shares of `a_1..a_{n_a}` and `b_1..b_{n_b}`, each in `{0,1}^L`.
- **Output to A:** for each `i`, the bit "some `b_j` has distance at most `t` from `a_i`".
- **Output to B:** for each `j`, the bit "some `a_i` has distance at most `t` from `b_j`".

Neither side learns distances, or which record matched which, or how many
records matched one person.

## How it works

1. **Distance.** For bits, `x XOR y = x + y - 2xy`. So the distance is
   `sum(a) + sum(b) - 2<a,b>`. Sums are free on additive shares. All
   `n_a * n_b` inner products are one matrix product, done with one matrix
   Beaver triple. Traffic for this step grows with `n_a + n_b`, not `n_a * n_b`.
2. **Compare.** `distance - t - 1` is negative exactly when there is a match. In
   arithmetic modulo 2^16, "negative" means the top bit is 1. A small boolean
   circuit computes that bit in 5 rounds without revealing the distance.
3. **Combine.** An OR over each row gives A's answers, and an OR over each column
   gives B's. Only then does each side open the other's answers.

Steps 2 and 3 use AND triples, one per AND gate.

**Offline phase.** The triples do not depend on any biometric. The two
organisations make them together with oblivious transfer, so there is no trusted
third party.
