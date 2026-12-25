# Fixed jieba source provenance candidate delivery

All paths below are under /home/qian-qi/.cache/ndu-omni-jieba-source-282018167c22-v1 unless explicitly absolute.
Candidate is SOURCE ONLY; no qualification, package import, build/install, model or cloud operation has executed.

## Implemented change
- candidate_v1/source/official_wheels.py: 459 lines / 25405 B / f4e72b4460c80ae61cca33f2db4492ffe52ee6149dad981aee6ef6fb499ed66b.
- candidate_v1/source/loaded_closure.py: 578 lines / 34026 B / e5f0c5148b0881b2ba65e219fab3953de625e68b53962cb8c9d7d98cab4ef24d.
- candidate_v1/source/torch_overlay.py is a byte-identical parent reference, 9468 B / de35313ebb911d415120fa5faa9af138b7e4a18e7c0c7c1a8a12a2a4a06bb67c.
- review_v1/FULL_PROFILE.patch: 16575 B / 6b1bf3676730bc419e21e7bd9e3905d036fb4ef460b5749779371d19b381d842.
- review_v1/STATIC_DELTA.json proves existing changes are only OfficialWheels.record, LoadedClosure.distribution and close. New fixed-source helpers are explicit. All other methods retain AST identity.
- Main protocol candidate_v1/PROTOCOL_ZH.md is the narrow new contract. Local METADATA/WHEEL/RECORD remain explicitly nonofficial build evidence.

## Fixed qualification ready for root publication
- qualification/fixtures.py 143 lines; check_jieba.py 163; RUNNER.py 144; PROTOCOL.md 17.
- Plan 36 cases / 36 named verdicts / 4 accepts / 32 rejects, one complete official source archive, 54 real official package files, no imported jieba/Torch or model.
- candidate_v1/SOURCE_BINDINGS.json: 23009 B / 6cf1834ef2b7f97a5a9fa4108ac6cf2b2d72686bcb27ee3ad48965e1b21ff769.
- review_v1/CANDIDATE_MANIFEST.json: 1153 B / cf78d043b6865615006bf52404e44361b7ca77cf7774d8cb78482b3659c6dbec; binds 9 files, 6 Python.
- Actual metadata H 1a2a4f57c0c-d253-16324 succeeded/0; 154 B stdout / 0 B stderr, both EOF, complete/durable/confirmed. It performed only AST, source/runtime identities and original tar-header inspection; 0 qualification.
- Runtime is existing CPython 3.14.4, 141 actual runtime source/native files. This does not claim Colab Python 3.13 runtime qualification.
- delivery_v1/QUALIFICATION_REQUEST.template.json has only two actual publication slots. Output/cache must remain absent until the sole dispatch.
- Proposed H 120 s / internal alarm 100 s / 512 MiB / CPU 100%; retained fixture/output <=64 MiB. No resource allocation is required.
- Receipt schema hepta.omni.jieba-source.publication.v1; files is exactly the 9 candidate relative paths. Each has bytes/sha256/content_readback_equal/git_blob_readback_equal; actual_ref requires real exit_code=0 and observed_commit matching source_publication.
- Root reviews/publishes exact bytes, fills actual receipt SHA/commit, then authorizes or dispatches the unique offline request. This delivery does not execute it.

## Preserved original and official source
- Original cloud parent remains publication 15bf5babd950817f8f1ed50c923aa0bab1d138ea / freeze ca3668375d4cdb2190039efa7752da802896d4bfb78461e076973e9f2a62fef1.
- Saved Owner wait 1/ECHILD and exact rejection are retained in delivery_v1/ORIGINAL_FAILURE_PROJECTION.json; provider exit 1/stopped is root's observed input, not a new provider query here.
- Official archive is reused read-only at /home/qian-qi/.cache/ndu-jieba-official-sdist-design-282018167c22-v1/jieba-0.42.1.tar.gz; 19214172 B / 055ca12f62674fafed09427f176506079bc135638a14e23e25be909131928db2.
- Official acquisition's exact request/start/status/read are in that directory's ACTUAL_SOURCE_ACQUISITION.private.json, 13719 B / 2a9f45ef7daa51f237d9b18bec25d190a06487efbc96b3445c093689ce99255f.
- This agent's saved-byte inspection H 1a2a4eb9e9c-d253-16223 exited 0 with 63/0 B dual EOF, complete/durable/confirmed. No duplicate archive download occurred.
- Full preparation receipts remain private under preparation_v1. Do not publish launch nonces or other tool-control values.
- A future full-profile assembly must preserve all other 19 parent source bytes / 30 inputs, append this explicit provenance contract, and bind its own new freeze/publication. No old cloud task, UNKNOWN key or provider state is altered.
