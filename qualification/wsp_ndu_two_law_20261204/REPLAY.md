# Replay and owner-input boundaries

## Public verification from a fresh directory

The tested platform is Linux with Python 3.12. The public path imports only Python
standard-library modules; it does not require NumPy, SciPy, a model checkpoint,
hidden features, a native binary, network access, or a credential.

```sh
mkdir /tmp/hepta-ndu-reader-replay
cd /tmp/hepta-ndu-reader-replay
python /ABSOLUTE/PACKAGE/PATH/verify.py --report result.json
```

Use a fresh directory name if that example already exists. `verify.py` resolves
the payload relative to its own file, never to the current working directory.
It creates and removes a separate temporary directory to reconstruct exact raw
details. The optional report path is the only retained replay output.
The report must be a new path outside this package; existing files are never
overwritten. Both Python entry modules explicitly reject `-O`, `-OO`, or a
nonzero `PYTHONOPTIMIZE` before importing modules or reading input data. This is
required because the frozen numerical verifiers use assertions as proof checks.
`VERIFIER_REJECTIONS.json` records tests of both optimization controls for both
entry modules, plus rejection of existing and package-internal report paths.

The expected result is `status: PASS`, 5,544 native argmax checks, 1,645 endpoint
and branch regenerations, 52,190 exact value checks and 52,190 exact differences.
Each law covers 442/350 states and 3,010/2,209 cost contexts. The v1 control must
retain `[89,136,167]` as strictly negative states only in the independent CTMC OOD
world. All v2 comparisons must remain nonnegative and all four joint-root
differences must be exact zero. A digest or numerical assertion failure is fatal.

The frozen vertex-arithmetic module and frozen 80-digit environment implementation
are imported without invoking their historical `main` functions. This preserves
their original bytes and avoids their environment-specific private paths. The
retained independent 100-digit audit is also included as source and evidence.

## Public assets and historical compressed identity

`ARCHIVE_INDEX.json` records each source SHA/length and its publication operation:

- `byte_copy`: archived bytes equal the retained source exactly.
- `gzip_to_xz_exact_raw`: gzip container omitted; decompressed JSON bytes preserved
  exactly, with historical gzip SHA plus raw SHA and new xz SHA recorded.
- `canonical_json_array_split_by_law_world`: four semantic objects, each xz encoded;
  `[` + comma-joined raw objects + `]` equals historical raw JSON byte-for-byte.
- `json_public_view_omits_private_head`: an explicitly derived view of the two
  gradient results, removing only `serialized_head_f64_le_hex`. Original SHA,
  length and omitted field are recorded; these views are not historical originals.

The xz records are sufficient for the portable verifier. A historical script
that insists on a particular original gzip file hash requires that original
container as an additional owner artifact; recompression on another zlib build
must not be assumed to match its bytes.

## Optional exact owner parameter readback

The public responses permit policy-value recomputation, but a checkpoint digest
cannot reveal hidden features or recreate inference. `OWNER_INPUTS.json` lists
the omitted artifacts and reasons. Required files for optional parameter readback
are the joint parent, native baseline, v1, v2 and gradient checkpoints, plus the
two pinned hidden audits. The owner supplies these existing files; the command
does not reconstruct them from a public hash and does not invoke a solver.

Create a private JSON object mapping each required complete SHA-256 to its actual
owner-side filesystem path. `OWNER_MAP_TEMPLATE.json` contains those seven keys
with placeholder values. Keep the filled map outside this publication directory.

```sh
python /ABSOLUTE/PACKAGE/PATH/verify.py \
  --owner-map /PRIVATE/PATH/owner-map.json \
  --report owner-readback.json
```

Every supplied owner file is hash/length checked. Owner mode verifies unchanged
non-head parameters, 11/39/147 changed words for v1/v2/gradient, L1/Linf budgets,
792 exact affine argmaxes per candidate, and 651 margin constraints per candidate.
It does not run new inference, certify a hidden population, rerun optimization,
or authenticate historical wall-clock measurements.

## Rebuilding the historical solvers

The frozen `compile_repair.py`, gradient algorithm, controllers and paired runner
are included unchanged. Their original plans contain environment-specific paths
and private input pins. Rebuilding weights therefore remains an owner operation:
materialize the exact pinned model/features/constraints in an isolated owner
environment and retain the original plans and execution controls. The optional
portable owner mode is a readback check, not a replacement solver or an automatic
rerun of the 50,000 gradient steps.

The public replay deliberately does not execute any historical launcher or
controller. Consequently it cannot accidentally start a native reader, a model
training job, a remote job, or a publication action. Original failures, raw launch
receipts and timing metadata remain readable as evidence.
