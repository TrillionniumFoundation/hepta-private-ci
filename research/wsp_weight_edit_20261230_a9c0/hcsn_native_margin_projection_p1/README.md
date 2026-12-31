# Native ten-class margin projection P1

The HIA kernel computes the Euclidean margin-set projection from scores and labels. It receives no sorted classes, active set, projection level, or known solution. The finite qualification completed 25 native calls: 15 successful calls and 10 required refusals. Read `REPORT_ZH.md`, `METHOD_ZH.md`, and `RESULT.public.json` for the numerical contract and limits.

## Source and execution identities

`margin_project10_q28.hepta` and `METHOD_ZH.md` are byte-identical to the frozen execution inputs. The two Python drivers in this public directory only replace three environment-specific root assignments with required environment variables. `SOURCE_IDENTITIES.json` separately records the executed and public hashes; the parameterized public driver bytes are not claimed as the bytes of the retained original execution. No native rerun was performed for publication.

`build_projection.py` requires `HEPTA_HIA_COMPILER_ROOT`, containing the retained HIA language package, direct x86-64 backend and GNU ld. The exact backend and runtime manifest identities are recorded in `SOURCE_IDENTITIES.json`; the full build receipt, imported-module source identities, ELF and object are in the private raw archive.

`qualify_projection.py` requires `HEPTA_PROJECTION_R1_REFERENCE` and `HEPTA_PROJECTION_R2_REFERENCE`. These name the complete owner-provided R1 and R2 evidence directories, not the small public summaries. The required private source/data records are:

- R1 `FIT_PROTOCOL.private.json`, its declared parent, development inputs, original `pen.py`, `weight_edit_core.py`, projection driver and runtime identity dependencies;
- R1 `fit_r1/TRAIN_design.private.f64le`;
- R2 `PROTOCOL.private.json`, `fit_r2/RESULT.private.json`, all four archived `lambda_*.theta.private.f64le` and their complete candidate NPZ files;
- the retained P1 `prepare_failed_p1/LAYOUT_DIAGNOSIS.private.json`, preserving the evidence for reconstructing the original Fortran matrix layout;
- the sealed loader `hia_agent_runner.py`, `hia_program_selfhost.py`, `native_mapping_identity.py` and `hia_agent_buffers.py` matching the pinned runtime manifest.

The original protocols bind their declared source/data paths and hashes. Relocated material must preserve those bindings or use a separately declared new reproduction protocol; no path rebinding is silently accepted. Original inputs, actual owner bytes and per-sample outputs are intentionally absent from this public directory.

For a separately numbered reproduction, use a new working directory with the source and required provenance, run `build_projection.py`, run `qualify_projection.py prepare`, then run `qualify_projection.py run --protocol-sha256 <new-frozen-hash>`. Set `OPENBLAS_NUM_THREADS`, `OMP_NUM_THREADS` and `MKL_NUM_THREADS` to `1`. The build and run create-only directories prevent overwriting an earlier execution.

## Scope

Five thousand real input rows mean the same 1,000 TRAIN examples in five fixed score states. The 1,491 synthetic rows include a maximum-size batch reusing fixed random scores. This is component correctness and bounded failure handling, with no new fitting, model selection, checkpoint publication, historical TEST evaluation or production activation. Full alternating optimization remains outside this native component.

The private original archive is identified by SHA256 `89b405834a0b203fa762113594fa66c8c3c945344363f40cba1f92d78808d257`. It retains both the rejected initial compiler invocation and the rejected initial input preparation; neither is counted as a successful execution.
