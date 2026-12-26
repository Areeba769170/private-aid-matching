# 04 — Security Analysis

**Status: a proof sketch for the honest-but-curious model. Not peer reviewed, and
the code is not audited.**

## Claim

If the two parties follow the protocol and do not work together, each party's
view can be simulated from its own input, its own output and the public values
(`n_a`, `n_b`, `L`, `t`).

## Why, message by message

| What a party sees | Why it reveals nothing |
|---|---|
| Its stored shares | Uniform and independent of the templates |
| `a - U`, `b - V` (opened) | `U` and `V` are uniform, unknown to both sides, and used once (one-time pad) |
| Opened bits in each AND | Masked by a fresh random triple, used once. The code refuses to reuse one |
| The peer's share of its own answer | Fixed by its answer and its own share, so a simulator can compute it |
| Offline messages | Simulatable by the security of the oblivious transfer |

The full argument replaces the oblivious transfers by ideal ones, then replaces
each opened value by a uniform one, one step at a time.

## Assumptions

- **Base oblivious transfer** (Chou and Orlandi 2015): Diffie-Hellman in the RFC 3526
  2048-bit group, with SHA-256 modelled as a random oracle. That group gives about
  112-bit security, and **it is not post-quantum**. An attacker who records the
  offline traffic and later has a quantum computer could recover the triples, and
  with one party's shares, the templates. This matters, because biometrics stay
  sensitive for life.
- **Extension** (IKNP 2003): AES-128 as a pseudorandom generator, and SHAKE-128 as a
  correlation-robust hash.
- **Channel:** authenticated and encrypted (for example TLS 1.3). The code does not
  provide this.

## What is NOT protected

1. **Cheating parties.** Someone who breaks the rules can corrupt the result, and may
   learn more than intended. Malicious security would need authenticated shares
   (as in SPDZ) and maliciously secure oblivious transfer.
2. **Made-up inputs.** An organisation could enrol a scan of a specific person to test
   whether the other side has them. No cryptography inside the protocol stops this.
   It needs rules on who may enrol and how often a match may run.
3. **Both organisations compromised together,** or forced to cooperate. This includes
   one authority with power over both.
4. **The capture device.** It sees the real biometric for a moment and must delete it.
5. **Repeated runs.** Adding one record and running again shows whether that record matched.
6. **Side channels.** Python and numpy are not constant-time.

## A mistake that is easy to make

In the base oblivious transfer, the receiver must check that the sender's value is in
the prime-order subgroup. If it is not, the receiver's replies show which choice bits
are 1, and the choice bits protect everything after that. The check is in
`ot._check_group`, with a test.
