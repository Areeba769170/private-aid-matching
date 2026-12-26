# private-aid-matching

**Privacy-preserving biometric deduplication of aid beneficiaries.**

Enabling humanitarian organizations to coordinate aid — without exposing the
vulnerable people they serve.

---

## What this is

In disaster and refugee settings, multiple aid organizations independently
register the people they help. To coordinate effectively — avoid
double-counting, fairly allocate scarce supplies, and find people who have
fallen through the cracks — these organizations need to know which beneficiaries
they have **in common**.

The problem: many displaced people have no documents and no consistent name or
birthdate, so the only reliable way to recognize the same person across two
organizations is **biometric** (e.g. a fingerprint or iris scan). But raw
biometric data is uniquely dangerous. Unlike a password, a fingerprint cannot be
changed if it leaks. A breached or seized database of refugee biometrics can
expose vulnerable people — and their families — to trafficking, persecution, or
violence, permanently.

**This project builds a way for two organizations to discover which beneficiaries
they share, using biometrics, such that no party — and no attacker who later
compromises a party — ever obtains a usable biometric, or learns anything about
the people the organizations do *not* have in common.**

## The technical challenge

This is harder than a standard private set intersection (PSI):

1. **Biometrics never match exactly.** Two scans of the same finger always differ
   slightly, so we cannot rely on exact-match techniques. We need *fuzzy* private
   matching: "are these two templates close enough to be the same person?",
   computed without revealing the templates.
2. **No one may ever hold a reversible biometric.** We operate on *protected
   templates* — transformed representations that can be matched but not turned
   back into the original biometric.

The contribution lives at the intersection: **fuzzy matching, over protected
biometric templates, computed privately between two parties.**

## ⚠️ Responsible-use commitment

This project exists to *reduce* the risk that biometric data poses to vulnerable
people. It would be self-defeating to be careless with that same data. Therefore:

- **We develop and test exclusively on synthetic and publicly available research
  data. We never use real beneficiaries' biometric data — at any stage, for any
  reason.**
- We do not claim that collecting biometrics from vulnerable populations is
  *safe*. Our position is narrower and honest: biometric collection already
  happens in the humanitarian sector, and *given that it does*, the matching step
  can be made dramatically safer than current practice. Reducing harm is the
  goal, not endorsing collection.

## Status

Phases 1 to 3 are done. This is a **research prototype**: honest-but-curious security, synthetic
data only, not audited. Do not use it with real people's data.

- [x] Motivation and human stakes — [docs/00-motivation.md](docs/00-motivation.md)
- [x] Problem statement — [docs/01-problem-statement.md](docs/01-problem-statement.md)
- [x] Threat model — [docs/02-threat-model.md](docs/02-threat-model.md)
- [x] Technical model — [docs/03-technical-model.md](docs/03-technical-model.md)
- [x] Security analysis — [docs/04-security-analysis.md](docs/04-security-analysis.md)
- [x] Prototype and results — [docs/05-results.md](docs/05-results.md)
- [ ] Cheaper offline phase, post-quantum base transfers, masks and rotations, malicious security

Related work, including the Janus system this is closest to: [research/notes/related-work.md](research/notes/related-work.md).

## How it works, in four lines

1. At capture, each template is split into two random shares, one per organisation. The original is deleted.
2. The two organisations compute every distance on the shares, without seeing any distance.
3. They compare each distance with a threshold, still on shares.
4. Each learns one bit per own record: "the other organisation has this person too". Nothing else.

There is no trusted third party.

## Try it

```bash
pip install -e ".[test]"
python -m private_aid_matching.cli demo      # two organisations, two processes
python -m private_aid_matching.cli breach    # what does a stolen database give a thief?
pytest                                       # 25 tests
```

## Results in short

| | |
|---|---|
| Full protocol, 50 x 50 records | 14 s and 383 MB offline, then 14 ms online |
| Online phase only, 1,000 x 1,000 records | 3.3 s, 37 MB, 27 rounds |
| Same answer as matching raw templates | Yes, in every run |
| Main limit | The offline phase is too expensive for large lists |

Error rates, assumptions and limits: [docs/05-results.md](docs/05-results.md).

## Repository structure

```
docs/         motivation, problem, threat model, technical model, security, results, journal
research/     notes on related work
src/          the protocol
  synthetic.py   synthetic iris-like templates
  sharing.py     secret sharing and refresh
  ot.py          oblivious transfer
  triples.py     offline phase
  matching.py    online phase
tests/        25 tests
benchmarks/   reproduces docs/results.json
```

## How this was made

The problem, scope and threat model (Phase 1) are by Areeba T. Shoaib. The Phase 2 and 3 design,
code and documents were developed with an AI assistant (Claude).

## License

To be decided (likely a permissive open-source license, so the work can actually
be used and built upon).
