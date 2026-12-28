# Frozen50 head-only readback on current saved H

Preparation only: no head, H, model, solver, or certificate replay has run.
Proposed key: wsp601614-currenth-head50-colab-20261220-v1

## Fixed scope

Use the already stored exact terminal-coefficient audit,102012B SHAe50991845c24e52de9376bc9d2870cde2da2c3acdc03ca01961d6ac894da1f20. Its98 supported states/99 comparisons contain50 stored nonzero kappa states. Read those existing entries; do not recompute/reselect lambda, aggregate coefficients again, or select new support.

The exact50 state positions are embedded in the protocol and checked against the stored audit. Preserve full2288 current H48, full row identities, original masks/labels/Q6 and the complete BP4 checkpoint. Read all98 audit identities to ensure domain/world/local-state mapping. No other state receives a new head forward.

Current H is the saved readback SHA09503668f821fa85c051c132f5f508fdaf5c999c57f40fedc3c0e1d39f634c0f. It is not substituted into the old LP archive. The prior H result and old numerical profile are provenance references, not a claim that the new Colab image is the historical desktop image.

## Exact operation order

Original joint_deploy.py is4445B,SHAc91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26. From stored F32 W2/b2 produce exactly representable binary64 values with shapes4x48 and4, in owned C-contiguous arrays. For each selected stored H row make an owned C-contiguous binary64 vector and verify its bytes equal that row's full-input bytes. Keep this declared layout.

Execute the original row-head and scalar terminal order:
  out = n["w2"] @ h + n["b2"]
  p = float(1/(1+np.exp(-np.clip(out[3], -700, 700))))
  q = [0., *out[:3].tolist(), 1-2*p, 2*p-1]
The two terminal expressions are executed separately as in the original. Do not replace them with +/-tanh, reuse one terminal by negation, isolate a single B dot, or use batch GEMM.

There are exactly50 new four-output row matvecs,50 scalar clip/exp/division paths and100 terminal expressions. Save all4 outputs, p and all6 scores. First-layer matvec/tanh, representation, full Actor, DP, gradients, optimizer, world generation, new labels, weights and candidate writes are all0. These50 heads are actual new computation, not copied data or zero model cost.

## Profile contract

Use the ordinary v14 scientific child with its existing CPU45/46,wall60,AS1GiB,FSIZE4MiB,NOFILE64,single-affinity,nice15 limits. Internal CPU39/wall49 checkpoints leave final-metadata margin; no guarantee of a measured finish time is made.

Before NumPy import set the six known thread environment variables to1; verify actual threadpoolctl counts are1. Require Linux x86_64 ABI, active fegetround()==FE_TONEAREST=0, and binary64 format. This is a declared current head profile. The previous NumPy2.3.5/SciPy1.17 gate is deliberately not imported or applied; no SciPy is needed.

Record actual Python/NumPy, CPU architecture, array shape/strides/contiguity/alignment flags, threadpool libraries and hashes, NumPy core image, actual mapped libc/libm/libpython images, executable, affinity and rounding environment. Recheck rounding around every head and repeat the same full profile after50 rows. If the profile changes, preserve outputs and explicitly withhold profile qualification. Do not retry or substitute a different profile.

## Saved evidence and failure accounting

Write each completed four-output head as binary64 little-endian (50x4,1600B at full completion), each completed p (50,400B), and each completed six-score row (50x6,2400B). Keep an append-only progress journal and row records with the frozen full state identity, stored H-row SHA, observed layout, four output words, p word, six score words, all six original Q words, and the exact word-equality flags. Compare exactly300 saved/current score words at full completion. Read back the actual legal lower-index-on-tie action for each of the50 rows, against the existing requested label; these are50 actual action readbacks, not new target selection or an end-to-end quality measurement.

The two separately executed terminals are retained even when numerically antisymmetric. Record both numerical and bitwise antisymmetry observations; do not assume either from the old aggregation, whose actual_terminal_antisymmetry_verified field is false. No gamma100 bound on exp or sigmoid is asserted.

Track started/completed head and scalar-sigmoid counts, started/completed terminal rows and expressions, completed row records, and all preserved output lengths. Before each such call append a durable progress record. If the process terminates between a started and completed record, the external result is partial/unknown for that call; absence of a final result is not permission to repeat it. Persist completed outputs immediately. Exceptions, changed profile, or changed input identities withhold qualification and preserve the evidence. No automatic retries, alternate row choices, profile changes, input replacement, or original-H overwrite are allowed.

All files are create-only in the ordinary scientific working directory. Individual output files are capped at4MiB, total outputs at8MiB. All14 input files are checked before import and after the run. NumPy and threadpoolctl must already exist; no installation is attempted. The observed external resource limits must match the ordinary v14 process contract. This worker does not alter limits, spawn processes, allocate cloud resources, or execute transport operations.

## What a later independent proof may use

A successful readback supplies the50 actual terminals for the already frozen99 comparisons and98 supported states. A separate exact replay may form n=sum(lambda_i A_i), T_new=-n dot r-sum(lambda_i d_i)-sum(lambda_i E_i), with the original Q147 center r and the candidate-Q-only error reserve E under explicitly checked floating-point premises. Positivity and T_new^2>rho^2||n||^2 would be a new necessary-domain certificate on these saved current H and this actual head profile. Such a replay must preserve both terminal expressions or independently validate the exact antisymmetry needed by the old kappa grouping.

This worker performs none of that replay: new lambda arithmetic, n, E, right-hand sides, certificates and LP calls are all0. It does not prove an all-candidate numerical model, restore the historical desktop runtime, validate the other2238 head rows, establish the full2288 action policy, compute root NDU, edit weights, or deploy anything. The current H files and old LP archive remain distinct immutable inputs.
