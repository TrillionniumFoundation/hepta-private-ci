# Exact known-drive temporal identification

**Prepared, not executed by this author before publication.** This directory
defines an exact finite arithmetic capability. It does not train on a task,
execute an HIA kernel, adopt a candidate, or generate confirmation labels.

## Sources

| File | Responsibility |
| --- | --- |
| `CONTRACT_ZH.md` | Units, complete ABI, width proof, rounding, statistical limitations |
| `protocol.json` | Fixed domain, named fixture lists and planned selected operation counts |
| `wide_integer.py` | Eight u16 magnitude limbs, canonical signs and bounded quantization |
| `reference_identification.py` | Observation validation, exact statistics and byte-level reference ABI |
| `fixture_cases.py` | Fixed boundary observations and rejection/ratio inputs; no random generator |
| `verify_identification.py` | Independent physical-unit Fraction oracle and fixed source-gated qualification |
| `README.md` | Execution gate, evidence and interface summary |

The native implementation belongs to the separate sibling directory
`hia_temporal_identification_native`. Its generator/build/caller must be pinned
and qualified independently. A successful reference run does not establish
native correctness. Both implementations use the exact ABI in the contract.

## Publication gate

Root publishes all seven files, verifies their commit, and copies the exact
bytes into a frozen directory. An external manifest has `publication_commit`
as a verified 40-character lowercase Git commit, and `files` indexed by exactly
these seven basenames. Each file entry has `sha256` and `bytes`. Root independently
records that manifest's SHA256 before execution.

```bash
python -B /ABSOLUTE/FROZEN_SOURCE/verify_identification.py \
  --manifest /ABSOLUTE/SOURCE_MANIFEST.json \
  --source-pin EXTERNALLY_RECORDED_SHA256 \
  --output /ABSOLUTE/FRESH_RESULTS_DIRECTORY
```

The checker itself does not fetch GitHub. It rejects optimized Python execution,
checks all source bytes before loading numerical helpers, compiles those exact
verified bytes into fresh modules, and never reads helper bytecode caches. It
checks source hashes again at completion. The output is create-only and outside
the source directory. Partial JSONL evidence and a failure receipt remain after
an exception; there is no automatic retry or threshold adjustment.

## Reference and future native interfaces

`reference_identification.apply_abi(source, output, workspace, counters=None)`
returns 80 for a candidate, zero for HOLD, or `0xffffffff` for rejection.
`source` contains n 22-byte `<iiiiHhh>` rows, while workspace is exactly the
16-byte `<QHhI>` header `(n, priorL, priorO, 1)`. Output length must be exactly 80.
HOLD and rejection preserve all supplied bytes; source and workspace remain
unchanged on success too. There is no caller scratch region.

`identify(rows, prior, counters=None)` is the logical reference API returning
exact limbs, canonical signs, coefficients and quantizer traces. It can express
the zero-information logical HOLD result; the byte ABI intentionally writes
no result in that case. Returning a candidate does not change any existing
model or grant owner admission.

`fixture_cases.valid_cases()` returns `(name, rows, prior)` tuples. Each row is
`(Hx, Hy, Zx, Zy, T, Ux, Uy)`. `rejection_cases()` returns
`(name, source_bytes, workspace_bytes, output_size)`; keep the 79/81-byte output
cases. `ratio_cases()` supplies pure arithmetic ratio probes, not extra native
f0 calls. The independent `observation_oracle(rows, prior)` in the checker
returns `(expected_candidate_bytes_or_None, details)`. `None` means zero-write
HOLD; retain the actual initial output bytes when testing it.

## Fixed coverage and counting

The plan contains 15 valid frames, with three HOLD and twelve candidate cases,
plus 23 rejected frames. There are 1,046 fixed observation rows; the four rows
in nonempty HOLD frames contribute no folds, leaving 1,042 folded rows.
The maximum-D fixture reaches D=2^81. Other cases exercise signed cancellation,
positive/negative half ties, clipping, mixed times/drives, order independence,
and a late invalid record that must not permit an earlier output store.

Twenty-two exact ratio probes each test both parameter ranges. Together with
the twelve two-parameter candidates this gives 68 planned quantizer calls.
Nine additional primitive probes cover carry/borrow, the maximum combined small
factor, cancellation, capacity overflow guards and negative-zero rejection.
These are arithmetic fixtures, with no teacher rollout or task-label generator.

The checker records named reference operation counters. They are not HIA calls,
hardware instructions or dense-MAC estimates. Native calls, optimizer updates,
adoptions and formal training/confirmation samples are all zero in this checker.
The input protocol's counts are plans until an actual result records them.

## Evidence and limits

Every frame retains its raw input/output bytes and independent expected result.
Every ratio retains its exact numerator/denominator and binary-search trace.
The output includes source snapshots, external pin, argv, UTC, Python version,
CPU/wall timing, complete named counters and an artifact index. Internal clocks
exclude Python startup and final manifest persistence; launcher receipts supply
the surrounding process boundaries.

The candidate globally minimizes the stated discrete algebraic residual over
its finite parameter box. This does not guarantee forward prediction quality,
correct physical parameters under noise/rounding, retention or improvement.
Known drive and complete state coordinates are necessary assumptions here.
Held-out quality, actual native execution, model identity, checkpointing and
transactional owner adoption remain separate, explicitly evaluated stages.
