# Frozen discrete shared-head margin study

This is a separate objective from the earlier 0.9 probability construction. There is one numerical SLSQP invocation and one F32 A3 candidate. All 36 target-versus-competitor margins are retained; no radius, retry, search or candidate selection is introduced. Returned multipliers and delta are not clipped. The fixed initial vector is max(c/scale, 0).

The construction uses original captured_h3 and the exact promoted original F32 base, B3 and A3 values. Its Fraction check evaluates the stored candidate's dyadic physical head and all margins, as well as update/prior squared norms. Floating primal/dual diagnostics are not a proof of minimum norm or rigorous bounds, particularly if a returned multiplier is negative.

The native stage reproduces original LayerNorm, the full 768-channel base/LoRA body, exact GELU, and base/LoRA head, group by group at [1,7,768]. It evaluates the original baseline once and the candidate once, using original Torch 2.13.0+cpu, single-threaded. The candidate only replaces A3. Native output margin comparisons use Fractions formed directly from returned F32 logit bits. Protocol acceptance requires all 36 stored and all 36 native margins >=1/1024, finite values, baseline identity and parameter preservation.

The solve margin is fixed at 1/512. Probabilities and NLL are descriptive only; no 0.9 threshold applies. A finite candidate from a failed solver is retained and evaluated once, without labelling it optimal. Invalid/nonfinite output is preserved as failure with no fallback. Existing outputs cannot be overwritten.

## Files and qualification

- margin_head_core.py: one solve, F32 factor storage, exact dyadic checks.
- run_head_margin.py: identities, construction seal, original native replay.
- one_row_construct.py: byte-identical prior sealed helper (SHA 1c9861c80eb76ac82144a38615a37e5c30b7891d0d21b04007ecf1b1eaa4de24). Only its identity/hash/save/cost utilities are called; its original construction and replay are not run.
- run_head_margin_stage.py: independent 120-second child bound and cost/log receipt. It requires JSON stdin with stage, receipt_root, operator_sha256, dependencies, source_root, entry, args and identity. The h supervisor also uses 120 seconds.
- Tests: nine numerical core checks and three synthetic identity/seal/failure/serialization tests. No real captured input or Torch execution is part of local qualification.
- Protocol and input manifest are unchanged originals. Actual input, candidates and exact witnesses are private and are not in this source archive.

## CLI

Both phases need these common arguments:

```
--inputs PRIVATE_INPUT.npz
--input-manifest GELU_INPUT_MANIFEST.json
--protocol MARGIN_HEAD_PROTOCOL.json
--protocol-sha256 6c10c21910373baa3f83136584d5a4b8db38c34f6cd7581871e9dbb2572dc1d4
--source-manifest HEAD_MARGIN_SOURCE_MANIFEST.json
--source-manifest-sha256 SOURCE_MANIFEST_SHA
--source-root SOURCE_ROOT
--out NEW_OUTPUT_DIRECTORY
```

Set OPENBLAS_NUM_THREADS, OMP_NUM_THREADS and MKL_NUM_THREADS all to 1. Run run_head_margin.py with --stage construct. Collect all four construction artifacts, verify the seal and its linked byte hashes, then use --stage native with the same common identity and --construction-seal FILE --construction-seal-sha256 SHA. Use a distinct native output directory.

Construction outputs: HEAD_MARGIN_CONSTRUCTION_RESULTS.json, HEAD_MARGIN_CANDIDATE.private.npz, HEAD_MARGIN_EXACT_WITNESS.private.json, HEAD_MARGIN_CONSTRUCTION_SEAL.json. Native outputs: HEAD_MARGIN_NATIVE_RESULTS.json, HEAD_MARGIN_NATIVE_ARRAYS.private.npz, HEAD_MARGIN_NATIVE_WITNESS.private.json. Each stage also has separate operator stdout/stderr/cost receipts. Scope is six exposed training groups; no encoder forward, unseen-data inference, production write, or global weight-identification claim.

