# Prospective fixed-candidate Q147 L1 certificate

This is a new multiplier-witness computation for an already exposed, immutable
candidate. The original successful HiGHS result retained no dual marginals.
Nothing here is described as recovery of the original solver's multiplier.
This plan is sealed before the one new NNLS call.

1. Bind the original Q147 plan/source, complete constraint archive, fixed
   targets, candidate, producer result, original derived model, B49 input,
   complete native reader, and both retained hidden-state audits by bytes/SHA256.
   Do not copy or alter those inputs, reselect targets, call the producer, train,
   or rerun any policy/native evaluator.
2. Reconstruct the 651 original action rows from retained hidden F64 words,
   original Q head, fixed B49 native terminal scores, and the sealed target map.
   Independently verify all protected words and candidate changes; compute exact
   final-delta feasibility, internal-2delta violations, and both norm budgets.
3. Propose a single nonnegative multiplier vector with SciPy NNLS, maxiter10000.
   Use the exact nonzero candidate coordinates as support. Use action rows whose
   absolute exact residual against the internal 2delta RHS is at most 2^-30.
   Solve `A_active[:,support].T y ~= -sign(candidate_delta_support)` once.
   Every other multiplier is zero. If it fails, retain the failure; no alternate
   NNLS threshold, optimizer, repeated solve, or changed candidate is permitted.
4. Convert the returned F64 multipliers to exact rationals and serialize/reload
   them. Compute the residual-penalty weak-duality bound with Fractions. Apply
   the predeclared finite exact scalar-ray evaluation in THEOREM.md; retain raw
   and scaled witnesses, all scalar candidates, and exact numerators/denominators.
   The scale operation uses no validation, test, model quality or new solver.
5. Report the actual candidate upper bound, lower bound, gap and relative gap.
   The diagnostic target is an absolute L1 gap at most 1/1000. Missing it remains
   a valid but weaker certificate; it does not authorize a second witness solve.
   Do not describe the internal 2delta system as feasible when it is not.
6. Run a separately written verifier without importing producer, main checker,
   SciPy or NumPy. It independently bit-decodes F64, reconstructs the full rows,
   and checks the serialized raw/scaled witness, finite scalar menu, all bound
   quantities, original margin feasibility, protected weights and input pins.

Resource choice: this is one 46-by-47 NNLS witness plus exact scalar arithmetic,
with approximately 8 MB of immutable local inputs already present. A fresh
Colab/Kaggle allocation or bulk upload would cost more than this small CPU task.
Use the existing cloud executor CPU, one pinned logical CPU, BLAS threads one,
low priority, 1 GiB address-space cap, CPU45s/wall60s per phase. No GPU allocation.
This is not ROG or Colab compute. Phase results/receipt must distinguish elapsed
and CPU time; total research and publication overhead are not claimed as solver
cost. The directory's output is created exclusively, so there is no silent rerun.

Structural census before freezing (no witness solve): 651 action constraints,
147 coordinates, 46 nonzero edits, 47 near-active rows under the fixed rule;
final margin feasible, 18 internal margin violations, L1 approximately59.992982.
The prior observations motivate this certificate and do not constitute a fresh
blind experiment.
