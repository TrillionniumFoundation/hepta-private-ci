# First-passage/reset → recursive NDU: frozen v1

This is a separate SOURCE_ONLY package. No case in this menu has been run by its author.
It does not modify the qualified Poisson/nonlocal Hamiltonian package.

## What is established on paper

- True Brownian first-hit density, killed kernel, bridge crossing probability, and reset renewal.
- Uniform Poisson intensity fails in the distance O(sqrt(dt)) boundary layer.
- Finite reset budget yields a nonexplosive process; positive but shrinking reset distances can explode.
- Instant reset uses a zero-time boundary relation, including event utility cost and budget decrement.
- A finite-budget stopped-BSDE recursion gives a unique bounded fixed-policy risk value.
- Interior NDU consistency and zero-order compatible boundary consistency have distinct scopes.

The continuous source formulas were checked against MIT's original Brownian-motion notes.
The BSDE construction uses the original authors' hosted paper and an explicit stopped-time
contraction argument; no unavailable full-text access is claimed.

## Reference qualification

Two independent finite lattice algorithms compare complete state laws:
tick propagation versus binomial reflection/first-hit renewal.
The 36-case menu contains 124 predicate checks, 24 full-law comparisons,
and two exact rational risk/boundary witnesses. There are zero new risk roots,
sqrt/exp evaluations, stochastic samples, native calls, or training calls.

The lattice is an explicitly finite model. Passing this menu would qualify that interface,
not continuous Brownian quadrature, production HCSN, or trained semantic quality.

## Files

- FIRST_PASSAGE_RESET_NDU_ZH.md: full theorem, counterexamples, scope and primary references.
- IMPLEMENTATION_CONTRACT_ZH.md: exact state, update order, timing, costs, gates and failure contract.
- lattice_first_passage.py: direct positive finite kernel.
- reflection_renewal.py: independent binomial/ballot renewal.
- qualify_checks.py: fixed checks and complete saved scientific rows.
- RUN_FIXED_MENU.py: frozen-source runner with create-only output and failure preservation.
- MENU_SPEC.json: immutable finite menu and budgets.
- SOURCE_FREEZE.json: bytes and SHA256 for the preceding eight files.

## Reviewed execution entry

After full review, use the already authorized normal owner and a fresh output sibling.
Provide the exact SOURCE_FREEZE.json hash from the delivery manifest, not an unverified live hash:

    python -I -S -B /absolute/source/RUN_FIXED_MENU.py \
      --freeze-sha256 FROZEN_MANIFEST_SHA256 \
      --output /absolute/fresh_output

No provider operation is implemented in this package.
The external owner must retain complete stdout/stderr and enforce wall 60 seconds,
CPU 45 seconds, memory 768 MiB, per-file 4 MiB and aggregate output 12 MiB.
The runner reads all files before imports, verifies each frozen identity,
and checks the complete identities again after completion or an exception.

The RESULT contains all full laws, all checks, actual counts, source identities,
and separate primary/integrity failures.
A final write/readback error also appears in bounded stdout alongside prior errors.
Source-only arithmetic constants and planned counts are not an execution receipt.

## Existing evidence kept separate

The predecessor nonlocal menu has been reported by Root as actually completed
(516 checks, 36 risk calls, 9 closed cases); it is a different operator and a different menu.
No prior result is copied or reclassified as a first-passage result here.

