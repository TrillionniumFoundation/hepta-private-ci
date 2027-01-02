# Point native candidate: build and cold-load contract

Status: source-only, AST parsed; no compiler or native kernel has run for this candidate.
The existing Model, Session, numeric weights and binary64_affine.hepta are unchanged.
This directory's source lock is prepared for the parent's independent pre-execution freeze.
The independent point oracle and its input vectors are not part of weight selection or this adapter.

## Public interfaces

- compile_kernel(hepta_root, kernel_source, output_directory) returns a receipt dict.
- CLI: python3 -B -m tools.hcsn.program_cell_20261231.object_tasks.hia_point_build --compiler PATH --kernel PATH --output FRESH_PATH
- NativePointHead(directory, model, *, expected_build_sha256, expected_artifact_sha256)
- head.point(model, bounds) returns the continuous (x, y) tuple; no floor/truncation is introduced.
- head.calls is read-only and increases after each actual adapter FFI return, including a rejected Core/ABI result.
- A successful point performs two FFI calls. Invalid geometry/model rejects before FFI.
- head.binding and head.receipt return detached copies.
- head.entry exposes f0 solely for separately counted generic raw ABI checks. Raw calls are not adapter calls.

The generic affine ABI admits data outside the point geometry domain.
Its six parameters are three pointer/uint64-length pairs; return is uint64.
Check upper32 ABI status before lower32 Core status. Point success requires the entire return to equal 8.
Each source frame is 128 bytes; output is 8 and workspace 2176. Actual F32 bytes widen exactly into both row prefixes.
All 40 point bytes, canonical full Model, Model ID and program ID are included in each runtime binding.

## Outputs and trusted recipe

A successful fresh build contains binary64_affine.hepta, checked_core.json, binary64_affine.so, build.json, ATTEMPT.json and COMMANDS.json.
build.json includes the exact consumer recipe, compiler checkout/source identities and the direct backend's actual linker/artifact receipt.
ATTEMPT.json distinguishes native_emitted_not_executed from failed. Partial outputs and commands survive a failure; no old result directory is overwritten.
This direct backend uses the pinned Python compiler to emit native code and GNU ld to link it. It does not claim a new B3 selfhost build.

The loader has NO convenience function that derives trusted expected digests from the package being admitted.
After the actual build, the independent owner must read back the complete artifacts, verify their declared source/build identity and freeze both hashes in a separate trusted qualification/publication record.
The two expected_* arguments must come from that independent record.
A caller that merely hashes an arbitrary supplied build directory has authenticated nothing; that is outside this loader's trust contract.
The loader also rederives its consumer-source recipe, checks the original HIA digest and checked Core, verifies model bytes, and loads a sealed private memfd snapshot.
Source dependency changes require a new explicit build/admission identity; metadata cannot silently bless a different binary.
Raw entry calls grant no Session/UI action authority. Parent and child may share the generic binary but bind their own Model identities.

## Hosted execution handoff

.github/workflows/hcsn-object-point-native.yml is workflow_dispatch only, has contents:read only, and has not been triggered.
It checks out the caller's exact reviewed private-ci commit and compiler dc7c2d68440cc030426054e19665b6f20a85290a.
The existing HEPTA_READ_TOKEN || github.token expression is retained; checkout failure must remain a real failure.
An isolated venv explicitly installs numpy==2.3.5 for the existing model reader and saves pip's dependency report.
The job only compiles. It does not import the independent oracle, call the native entry, run a model task, or operate an application.
The parent will add/execute its independently frozen qualification after source review; this build-only workflow is not evidence that qualification ran.
