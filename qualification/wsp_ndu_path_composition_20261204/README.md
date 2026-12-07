# Finite policy / native Q32 NDU composition qualification

The actual, unmodified `codex_hepta_ndu::evaluate_recursive_utility` function
was compiled from archived source and called on ten fixed paths. An independent
integer/Fraction verifier matched **all 534 raw Q32 utility words and all ten
receipt digests**, including signed ties-to-even, projection order and a 512-event
path. All ten native receipts retain `DENY_ALL`.

This is a research qualification archive. It adds no production call site,
changes no guard or online module, does not modify any learned model, and does
not requalify an older rejected policy. Native computation is **per path**;
probability mixtures are exact external calculations, not a new native stochastic
NDU interface.

## Read first

- [Chinese report](REPORT.zh.md): results, actual costs, source/build boundary,
  retained failure, and the connection to the newly qualified Q147 policy.
- [Mathematical composition note](theory/THEOREM.md): action-cell feasibility,
  new-policy occupancy, statewise retention, typed costs and clipped Q32 utility.
- [Replay instructions](REPLAY.md).
- [Actual Q147 follow-up](actual_q147_followup/REVIEW.md): a real negative
  one-step advantage compensated by a complete policy improvement, distinct
  from the synthetic clipping counterexamples.

## Evidence layout

| Directory | Evidence |
|---|---|
| `theory/` | Frozen derivation, prospective plan, eight exact synthetic cases and execution receipt |
| `native_attempt_v1/` | Original sealed offline build attempt; retained dependency-resolution failure before compilation/native calls |
| `native_successor_v2/` | Dependency-only successor, original source archive, direct official crate archives, resolved lock, real native outputs, independent readback and durable execution receipts |
| `actual_q147_followup/` | Byte-exact retained native summary and a read-only consistency review; no additional policy experiment |

Run the standard-library archive verifier:

```bash
python verify_bundle.py /absolute/path/to/this/directory
```

It verifies file identities and archived source/dependency contents, then replays
the independent arithmetic readback in a temporary directory. It does not
recompile Rust, read a checkpoint, contact a provider, or mutate archived evidence.

The original Rust crate files are byte-identical in `ORIGINAL_SOURCE.zip`.
Isolated generated manifests omit unrelated workspace members and dev-only
dependencies. Consequently this is an actual-library qualification, **not** a
claim that the whole production workspace or full repository CI passed.
