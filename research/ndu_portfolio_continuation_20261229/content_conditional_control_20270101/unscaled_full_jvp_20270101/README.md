# Full unscaled NDU JVP: preserved v1 failure and verified v2

## Current result

The current candidate is **v2**, frozen by SHA256
`c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831`.
One actual qualification completed 15 root attempts: 13 accepted and two declared
numerical declines. Nine malformed inputs were rejected before any root attempt.
The three v1 counterexamples now satisfy independent strict reference bounds.
No new model, native, HIA or owner invocation occurred.

The accepted bounds apply to the exact finite values represented by each node's
input F64 words. Child value and tangent uncertainty is not propagated through
an entire recurrence by this version. The fixed-precision cancellation decline
does not mean its mathematical tangent is unrepresentable: the true tangent
in that case is zero, while the proposed numerical interval remains unresolved.

Files at this directory's top level preserve the historical v1 implementation,
its original 180-root qualification and the later independent counterexamples.
They are evidence for the failure and repair, not the recommended solver.

## Source and evidence

- `v2/SOURCE_FREEZE.json` binds the six executed source/protocol files.
- `v2/actual_v2_c7674a2d/` contains the original result, process receipt,
  stdout, stderr and independent readback.
- `v2/ACTUAL_READOUT_ZH.md` explains actual counts and limits.
- `v2/JVP_V2_INDEPENDENT_REVIEW_ZH.md` records the separate mathematical review.
- `v2/ROOT_READBACK.json` records the root's read-only check of source
  identities, accepted rational error inequalities and work totals.
- `independent_audit/` preserves all three v1 failures and rigorous bounds.

The saved v2 result has SHA256
`b0df885406bcf9cc776b3d53283a1c4e3e42a32061d175833e8cc2d34f0f2bfa`.

## Read the saved result without running roots

Run from this directory, using a new output path whose parent already exists:

```bash
python -B v2/readback_actual.py \
  --candidate-root v2 \
  --historical-reference JVP_QUALIFICATION.json \
  --rigorous-reference independent_audit/RIGOROUS_BOUNDS.json \
  --output /tmp/ndu-c767-new-readback.json
```

This command checks the exact saved run. It does not execute another numerical
qualification and intentionally rejects a differently timed or modified result.

## Perform a separate new qualification

The following command executes another 15-attempt qualification; it must be
counted as new work. It reuses the historical reference records and does not
rerun their 170 Decimal inverse calculations.

```bash
python -B v2/qualify_v2.py \
  --freeze-sha256 c7674a2df3d38b1c7001e36d318f40511398f176d7b8d070206dabefc7a2b831 \
  --historical-reference JVP_QUALIFICATION.json \
  --rigorous-reference independent_audit/RIGOROUS_BOUNDS.json \
  --output /tmp/ndu-c767-new-result.json
```

The output file must not exist. Preserve all frozen source bytes and archive any
new result under its own identity. Acceptance tolerances, numerical declines,
fixed-policy scope and the distinction between per-node and whole-chain error
are specified in `v2/V2_PROTOCOL_ZH.md`.
