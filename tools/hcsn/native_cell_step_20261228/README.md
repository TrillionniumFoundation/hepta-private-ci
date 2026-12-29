# Native channel-input cell step

One HIA-generated machine-code entry now computes all renewal coefficients
and both next states. Its five inputs are Q24 call, put, hit, duration, and
packed state; Python passes no precomputed coefficient into this entry.
The previous phi module, bridge, artifacts and publication remain unchanged.

This closes the external coefficient-assembly gap for the specified bounded
channel-input recurrence. Channel generation, neural projections, gradients,
training and production adoption remain separate work.

## Exact ABI and numerical profile

`CONTRACT.json` fixes unsigned Q24 channels in [0,1], Q24 duration in
[1/20,1], and two Q24 states in [0,1]. The actual duration word minimum is
838861, the ceiling of 2^24/20. Boundary B occupies high32 and ready A low32
in both input and output. Inputs and output are ordinary u64 words; the entry
uses five SysV arguments and one result.

`hcsn_cell_step_q24` calculates these stages inside HIA:

1. Round the two rate-duration products to Q24 and call the retained native
   exp and stable D functions; enlarge their intervals for input rounding.
2. Compute directed bounds on `1/(1+2*hit)` using integer division.
3. Assemble hit-duration, coupling, steady value and all five coefficient
   intervals using directed Q30 arithmetic; handle rb subtraction safely.
4. Floor the lower coefficient endpoints to Q24 and verify exact unit-box
   and contraction guards.
5. Update both states from the same old state, round to nearest Q24 with
   ties upward, and return the packed result.

`THEORY.md` proves full-domain interval widths, u64 safety, invariance and
contraction. The uniform state-error bound, at the represented inputs, is
`109625/(3*2^30)`, about `3.40321e-5`, over an arbitrary number of steps.
For values before channel/time input quantization, a separate representation
error budget is required. This result does not silently extend that bound to
an unquantized full model.

## Actual execution

The source-pinned HIA direct x86-64 compiler at Hepta commit
`321daf28ef230a532f0f382469a9f6fc4f4fa249` built the first attempt successfully.
The complete build process took 0.5654025248950347 seconds. The new entry has
140 Core operations and uses a small native positive-difference helper plus
the unchanged exp/phi/D Core. No C, Rust or LLVM numerical implementation is
substituted for these functions.

`CELL.so` is 34,592 bytes, SHA-256:

`a6a995138ea1b7f8243a3bbd0bac96292a1b4f58e8dde83593e309a7da931f9d`

The exact ELF, object, machine text, generated and canonical Core, compiler
source pins and build receipt are under
`research/cell_rsi_audit_20261228/native_cell_step/public/build_attempts/native_cell_step_stage1/build/`.
Account paths in metadata have disclosed projections; binary and Core bytes
remain original. No failed build or qualification attempt occurred in this
stage. The failed earlier phi-generator attempt remains in the phi publication.

| Qualification item | Observed result |
| --- | ---: |
| Frozen edge/random single-step inputs | 2,599 |
| Feedback trajectories | 6 x 64 steps |
| New complete-step native returns | 2,983 |
| Prior bridge exp/D native returns | 1,152 |
| Prior bridge affine native returns | 768 |
| Total successful native entry returns | 4,903 |
| Illegal-input native child calls | 10, all SIGABRT |
| Exact rational coefficient checks | 17 cases, five coefficients each |
| Largest isolated-step error | 2.8827755983414245e-7 |
| Largest feedback-state error | 6.92201257479433e-6 |
| Largest propagated trajectory bound | 1.4569258855447349e-5 |
| Largest new/prior state difference | 3/2^24, about 1.78814e-7 |
| Complete qualification process wall time | 5.437300556997798 seconds |
| Child CPU time including baseline/probes | 5.371935 seconds |
| Mismatches, failed checks, forced timeouts | 0 |

The six trajectories exercise zero channels, maximal channels, equal rates,
adjacent rates on both sides, switching endpoints and seeded controls. Each
new-step return feeds the next new-step invocation. A fresh subprocess runs
the unchanged previous bridge on the same controls with its own actual native
feedback, and both are compared against the same 80-digit real recurrence.
The prior bridge's largest error on these controls is also about 6.92201e-6.
This is a distinct conservative rounding profile; no accuracy superiority or
bit identity to the earlier Fraction bridge is claimed.

## Scope of validation and cost

The exact integer specification is independent of the Core instruction
construction. Every actual packed return matches it. Independent factorial-sum
rational enclosures and high-precision real formulas check the real quantities.
The interval-width summary covers every valid test input, including feedback;
these widths are specification intermediates, not an extra native diagnostic ABI.
`PROOF_ADDENDUM.md` gives an explicit algebraic positivity and row-sum argument
added after independent review, without changing the frozen executable sources.

The old bridge uses five external native calls per feedback step; the new kernel
uses one. This is an entry-count fact, not a measured speedup. The outer process
wall time is 5.437300556997798 seconds; the qualifier's internal timer is
5.254348327998741 seconds. Both include Python checks, rational arithmetic,
baseline execution and persisted evidence within their respective timer scopes.
No training, dataset evaluation or model quality claim follows.

All-input mathematical bounds concern the stated integer algorithm. The generic
runtime machine-refinement profiles do not cover this entire five-function
program. Source-pinned direct compilation and passing finite machine calls are
not presented as a general all-input x86 refinement proof or execution authority.
No production slot, generation or model-adoption state is changed.

## Reproduction

On Linux x86-64 with Python 3.12 and mpmath 1.3.0:

```bash
python3 -B tools/hcsn/native_cell_step_20261228/run.py \
  --native research/cell_rsi_audit_20261228/native_cell_step/public/build_attempts/native_cell_step_stage1/build/CELL.so \
  --prior-native research/cell_rsi_audit_20261228/native_phi/public/build_attempts/native_phi_stage2/build/PHI.so \
  --out /tmp/hepta-native-cell-step-replay
```

Use a new output directory. The runner checks native and generator identity,
records source freeze and process exits, enforces CPU/wall/memory/file limits,
and retains partial journals on failure. Rebuilding uses the same
`build.py --compiler-root PATH --out NEW_DIRECTORY` pattern with the exact clean
compiler commit. A different compiler creates a different qualification target.

## Public evidence and exact reconstruction

`public/PUBLIC_MANIFEST.json` lists every logical file, original digest,
public digest, projection and ordered storage parts. The reusable packer is the
unchanged `native_phi_20261228/package_public.py`; its digest is recorded.
Five metadata files have account/work-directory paths replaced by placeholders.
Inputs, outputs, certificates, ELF and Core preserve their original bytes.
Original private archives and unprojected local directories are excluded from
publication. Every public piece is at most 400,000 bytes.

For a logical path, concatenate its `parts` in manifest order, decompress when
`encoding` is `gzip`, then verify `public.bytes` and `public.sha256`.
The source hash is separate when a path projection changed the data. Important
logical paths are:

- `qualification_1/qualification/NATIVE_RETURNS.jsonl`: complete five-word
  requests and packed returns with attempted/observed/durable counts.
- `qualification_1/qualification/OBSERVATIONS.json`: every integer specification,
  real reference, interval, exact error allowance and state-feedback row.
- `qualification_1/qualification/RATIONAL_CERTIFICATES.json`: full rational
  endpoints for the 17 independent coefficient-reference cases.
- `qualification_1/qualification/prior_bridge/TRAJECTORIES.json`: all baseline
  controls, states, coefficients and propagated bounds.
- `qualification_1/qualification/prior_bridge/NATIVE_RETURNS.jsonl` and
  `qualification_1/qualification/prior_bridge/renewal/NATIVE_RETURNS.jsonl`:
  the baseline's actual primitive and affine native calls.

These numerical files have no path redactions, so their original and public
digests are identical. Saved-byte replay needs no further native calls.
