# Read-only recount for the fixed-hidden ridge diagnostic

This directory supplies an independent evidence checker for the frozen
`head_ridge_diagnostic` experiment. It is separate from that experiment's
source and transport manifests. Preparing this tool does not run a population
model, solve a new ridge system, compile or load native code, or fit any real
audio candidate. At the preparation snapshot, no scientific ridge artifact has
been processed with this tool.

## Admitted evidence

Only the three fixed seeds `271`, `577`, `911`, their two fixed candidates
`initial_hidden` and `stage2_hidden`, and the four original `old_cal`, `new_cal`,
`old_dev`, `new_dev` inputs are admitted. The diagnostic protocol and composite
source manifest hashes are fixed in the checker. All 25 executed source roles
and all 24 prior reference-record hashes are checked against those identities.
The original arrays are decoded only after a complete two-candidate seal has
been checked. The tool has no historical-test input argument or dataset search.

The scientific directory is expected beside its retained `native` directory,
as unpacked from the official artifact. The native library is hashed and its
compiler receipts are compared; it is never loaded or called by this tool.
Complete scientific artifacts are required. A missing result or a retained
scientific failure is rejected as incomplete. Original inputs and receipts are
opened read-only; the single output JSON must have a new filename.

## Recounted claims

The checker verifies the original 304 parameter slots and exact eight-array
shape/dtype contract. It compares the canonical bytes of all 174 hidden slots
against each sealed base, independently checks the recorded parameter hashes,
and checks that the original 130 head slots contain the saved folded head.
The initialized candidate's original random head is replaced, just as the
stage-two candidate's previous head is replaced.

For each candidate it reconstructs calibration means, population standard
deviations, the fixed `1e-8` floor, label means, regularized Gram matrix and
right-hand side from the saved calibration features and original calibration
labels. It then checks the **saved** coefficient matrix through the residual
`G @ A - rhs`; it does not solve for another coefficient matrix. It verifies the
rowwise fold `W=A/scale[:,None]` and `bias=meanY-meanF@W`, the ridge objective and
penalty, and the declared positive-regularized system statistics. Matrix
singular values and Gram eigenvalues are descriptive recalculations of saved
features, with no fitting, parameter selection or alternate solution.

All eight candidate/panel prediction arrays are checked against their hashes.
Labels, speaker indices and record indices must equal the original panel.
Logits are recounted from the saved features and folded head; accuracy, cross
entropy and one-hot squared error are recomputed from those logits. Calibration
features must exactly match the saved calibration feature cache. The fixed
mesh statistics are checked algebraically, including the head-amplification
bound. No fine-grid trajectory is rerun.

The exact 29-phase sequence is checked, including both candidate serializations
and the two-candidate seal before development decoding. Phase and full CPU
arithmetic, compiler-child cost inclusion, one fixed solve per candidate,
one fixed mesh diagnostic per candidate and one decode per development panel
are checked. Candidate phase subtotals are reported alongside shared work and
the full new workflow. The exact earlier stage-two fitting/full-workflow costs
and earlier stage-one development-workflow costs remain present; initialization
and inherited BP weights have distinct provenance.

## Limits

This is an artifact recount, so it relies on the already reviewed frozen
producer for feature construction and the original model initializer. It does
not reproduce a population forward pass or prove the saved initial law from a
second implementation. The phase sequence and reviewed producer support the
seal-before-development claim; the receipts are not independent wall-clock
timestamp witnesses.

A passing recount establishes agreement between retained evidence and its
reported statistics. A recorded mesh failure remains a mesh failure, even if
the recount itself passes. Recounted ridge results remain posthoc because the
development panels were seen in earlier stages. This diagnostic cannot establish
that the full network was trained without BP, that semantic weight programming
replaced supervised optimization, or that a small linear-solve time represents
the whole training cost.

## Usage

From the qualification root, after a complete official artifact is available:

```sh
python -B audio_population/head_ridge_recount/recount_head_ridge.py \
  --qualification . \
  --data /path/to/four_fixed_caldev_inputs \
  --runs /path/to/seed_271/scientific \
  --allow-incomplete \
  --output /path/to/new_seed_271_recount.json
```

`--allow-incomplete` permits an interim report with fewer than all three seeds;
it does not permit a partial scientific artifact or substitute a seed. For the
final report, list all three scientific directories and omit this flag. No
input is inferred from a directory scan. The checker uses one numerical thread
and reports its own post-import audit cost separately from scientific costs.

The preparation checks in `STATIC_CHECK.json` only parse the source, inspect
its import/call surface and verify existing text/reference hashes. They do not
decode any real array or execute the recount function.
