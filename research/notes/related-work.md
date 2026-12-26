# Related work

Based on reading the papers' abstracts and the sections named below, not every proof.

## Janus — the closest work

Edalatnejad, Lueks, Sukaitis, Graf Narbel, Marelli, Troncoso. *Janus: Safe Biometric
Deduplication for Humanitarian Aid Distribution.* IEEE S&P 2024. <https://arxiv.org/abs/2308.02907>

- **Solves:** checks, when one person registers, whether they are already registered in the
  same aid programme. Designed with the International Committee of the Red Cross.
- **How:** three versions: two-party computation with garbled circuits, somewhat homomorphic
  encryption, and trusted hardware. In the two-party version, templates are **also secret-shared
  between two parties**, so that idea is not new here. It also refreshes its protection over time.
- **Difference from this project:** Janus answers one query at a time inside one programme. This
  project matches two whole lists from two organisations, and tells each side only about its own
  records. Working on whole lists lets all distances share one matrix triple.
- **Where Janus is stronger:** it is a full system with a real partner, stronger protection
  against some active attacks, and a homomorphic version that handles thousands of users.

## Private iris matching at large scale

Bloemen, Gillespie, Kales, Sippl, Walch. *Large-Scale MPC: Scaling Private Iris Code Uniqueness
Checks to Millions of Users.* 2024. <https://eprint.iacr.org/2024/705>

- **Same skeleton as ours:** distance as an inner product on 16-bit shares, comparison through the
  top bit, then an OR tree. We follow this structure.
- **Difference:** three servers with an honest majority, which removes the need for triples and is
  much faster. We have only two parties and no third server, so we pay for an offline phase.
- **Also handles** masks and rotations, which we do not.

## Fuzzy private set intersection

- Garimella, Rosulek, Singh. *Structure-Aware PSI, with Applications to Fuzzy Matching.* CRYPTO 2022.
  <https://eprint.iacr.org/2022/1011>
- van Baarsen, Pu. *Fuzzy PSI with Large Hyperballs.* EUROCRYPT 2024. <https://eprint.iacr.org/2024/330>

These avoid comparing every pair, but each party holds its own points **in the clear**. Here,
nobody may hold a readable template, so the inputs themselves must be shared.

## Building blocks

- Beaver, *Efficient Multiparty Protocols Using Circuit Randomization*, CRYPTO 1991 (triples)
- Gilboa, *Two Party RSA Key Generation*, CRYPTO 1999 (products from oblivious transfer)
- Ishai, Kilian, Nissim, Petrank, *Extending Oblivious Transfers Efficiently*, CRYPTO 2003
- Chou, Orlandi, *The Simplest Protocol for Oblivious Transfer*, LATINCRYPT 2015
- Daugman, *How Iris Recognition Works*, IEEE TCSVT 2004 (iris statistics)
