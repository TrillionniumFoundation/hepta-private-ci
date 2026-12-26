# Private input restoration and replay boundaries

This publication contains frozen experiment code, analysis and bounded receipts. It excludes the E6 checkpoint, weight bodies, truth NPZ, private source-closure mirrors, full forwards, random tapes and binary cloud shards.

The scientific source commit remains `f3f73e2a24371ddea2d72e50733649bb4c50d298`. `program/FROZEN_PROTOCOL.json` is 7460 bytes with SHA256 `f91d69794557cf03fefc9e21ecf1289c5221ca29ed18e612e687a97ca57d74b8`. Later repository commits do not change that identity.

## Authorized immutable inputs

Create `program/private_inputs/` and restore these exact files from the authorized research archive:

| Relative path | Bytes | SHA256 |
|---|---:|---|
| `e6.json.gz` | 162017 | `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4` |
| `B49_BODY196.f64le` | 1568 | `471acc6fb29e3d36f0093cf8c4bdd5bb20f3a8ee271730df63918283448f9f33` |
| `gradient49.f64le` | 1568 | `c654ce8de4064c5cac86cd3b36e5d96db00dfcc115a35dd1717db701775fb2a6` |
| `history6032.sha256.bin` | 193024 | `13e28124af53a131e0235fe385d08e8230e3eb6dd0a742cb1552986037694b09` |

Restore the 18 original closure files under `program/private_inputs/source_closure/` at paths recorded in `SOURCE_CLOSURE_PINS.json`. Restore that metadata file verbatim as `source_closure/SOURCE_IDENTITY.json`; it is 3318 bytes, SHA256 `513a41c9cf3066b22eefa288cb7a5c787d9f8e5fa7f8aa63e7c343c7dbc0f643`.

Authorized archive locators from the older frozen research records:

- E6 and closure: six-arm confirm64 archive, `allowed/e6.json.gz` and `source_closure/`.
- B49: shared-head exact-active repair, `real_once/repair/CANDIDATE_BODY196.f64le`.
- Historical gradient: matched-dual-gradient, `real_once/exact/original_rhs.BODY196.f64le`.
- History: Fresh512 confirmation, `confirmation_once/generation/NEXT_KNOWN6032.sha256.bin`.

The history mirror was reconstructed byte for byte from the original 6032-line JSONL, SHA256 `5eb27423635bc16a0b836fbc59a6a697c1fd0b7956511d69dd8a70bcbc686c9a`. The original generator formed this set from prior5520 plus all Fresh512. Fresh512 is discovery data here. Input hashes do not supply private bytes or imply permission to publish weights.

## Verification and replay

Use Python, NumPy, SciPy and threadpoolctl. Actual runtime versions and BLAS are recorded by the execution receipt. Before imports, set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS`, `MKL_NUM_THREADS`, `NUMEXPR_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS` and `BLIS_NUM_THREADS` to `1`. Run interval/experiment-contract tests in `program/`; analysis tests need no checkpoint.

`qualify_seen_fixture.py` records the actual qualification on an already exposed archive world. Its paths identify that environment. Restore the same authorized fixture; substituting a new world changes the qualification.

`run_experiment.py` performs a new one-shot experiment with fresh entropy and refuses to overwrite `scientific_evidence`. Re-running it is not exact replay. To replay, obtain the authorized original shards, verify their hashes, concatenate in order, safely extract the gzip tar, then verify every extracted file against `archive_manifest.json`.

The private evidence contains frozen bodies, saved tapes/worlds, sealed full Actor outputs, law graphs, exact PMFs and costs. Use those exact bodies and publics. Do not redraw, re-fit after viewing confirmation, hide rejected candidates, or call an engineering retry an independent trial.

`analysis/exact_fit_bound.py` checks the saved numeric fit and body identities, then calculates exact convex bounds without training. FOSD/cohort checks read saved PMFs. A small fit gap does not prove policy quality or production NDU.

## Cloud provenance

Formal request: `belief-joint-dev64-confirm128-7b12-v1`. Private CPU600 allows 28 shards ≤2 MiB, summary, archive manifest and two automatic attestations. Account contention was resolved before scientific entropy; compute amendments retain the same source/bundle/protocol hashes.

Full cloud/private manifests and process logs are excluded by default. Only bounded, reviewed receipts should be added publicly. Failed or partial scientific evidence must remain identified and preserved.
