# Separate execution wrapper for the compiled follow-up

This directory owns transport and failure preservation for the explicitly exploratory compiled-population follow-up. It does not modify the original four-arm experiment, its twenty frozen source files, its three completed candidates, or their results. The scientific follow-up protocol and actual backend identity are owned by the parent `stage2_compiled` directory. The wrapper does not establish scientific correctness or confer permission to dispatch a prepared source.

## Reuse verified inputs, add a small source overlay

Each seed first reads the original four content-addressed input parts, checks each byte count and SHA-256, and reconstructs the original 617,491-byte mother archive. It checks that complete archive before extracting it into a fresh seed workspace. It also checks for `cc` using `shutil.which`; this probe does not invoke the compiler. Missing input parts, altered bytes, or an unavailable compiler produce a failure archive before any scientific child starts. No installation, alternate compiler/backend selection, runtime allocation, or account change occurs here.

The stage-two overlay is embedded in each generated source and verified by its full SHA-256, member set, and per-member SHA-256. Extraction rejects traversal, symlinks, duplicate/noncanonical names, and collisions with existing files. The old twenty source identities and four input-role identities are checked independently. The overlay is allowed to add reviewed backend code, the new runner/protocol/manifest, and frozen stage-one reference records. It cannot replace a file from the original package.

The actual call is to the frozen `run_compiled_population.py` entrypoint with `--data` pointing to the original package inputs, `--output` pointing to a new scientific result directory, and `--build` pointing to a separate fresh native-build directory outside the package. Build and scientific work are the runner's responsibility. The wrapper captures both directories, including partial build/scientific evidence after a failure.

## Separate identities and clocks

Workspaces are indexed by the overlay SHA-256 and seed. A previously existing workspace or declared result artifact is preserved and rejected rather than reused for another fit. Seeds are 271, 577, and 911; actual ordering is enforced by the orchestrator. The artifacts are named `audio_population_compiled_seed_<seed>.zip`, distinct from the original experiment's artifacts.

Every generated source must remain within the official 256-KiB source limit. The preparation helper checks this limit, parses each generated source, and binds it in `TRANSPORT_MANIFEST.json`. The original archive, overlay ZIP, and base64-bearing generated sources stay outside the Git repository. The manifest and execution protocol carry identities and semantics without embedding those large transport blobs.

Each official job has a 600-second wall cap. The wrapper gives its sole scientific child 540 seconds, followed by bounded interrupt/terminate/kill grace periods and a packaging reserve. This cap is an execution safeguard, not the fit budget: the runner preserves the separately frozen 30-process-CPU-second admission rule. One-thread BLAS/OpenMP environment variables are inherited by the scientific child. The wrapper records child-tree CPU, including a compiler descendant reaped by that child; the runner records its separate compilation, verification, fit, and full-workflow clocks. Final ZIP writing and provider transfer/queueing are outside the wrapper's explicitly named pre-packaging wall clock.

An exception, timeout, missing compiler, failed numerical gate, or scientific failure must retain its precise status, stdout/stderr, available scientific files, available native build files, and their inventory hashes. A result archive is not itself evidence of scientific success. The orchestrator must inspect both the official terminal receipt and the archive's `scientific_complete`/failure records, retrieve failures too, and preserve the original scientific identity when reconciling uncertainty.

## Preparation and required dispatch gate

`build_transport.py` reads the frozen `EXECUTION_PROTOCOL.json`, the exact original mother archive, and the exact reviewed overlay. It then produces three immutable temporary sources and the public transport manifest. It performs no compilation, data-array decoding, fitting, cloud transfer, or cloud dispatch.

The final scientific source/manifest/protocol, execution protocol, transport helper identities, and generated-source hashes must be reviewed and published before the coordinator explicitly authorizes execution. Prepared files alone do not satisfy that gate. No quality-dependent retry, seed replacement, optimizer change, or baseline rerun belongs to this follow-up.

`WRAPPER_PREFLIGHT_CHECK.json` records two synthetic fault injections against the actual wrapper: missing original input and missing `cc` after four synthetic parts are verified. Both preserve an explicit failure artifact with zero scientific children, compiler invocations, or fit updates. These checks use temporary synthetic roots and do not read real examples or establish any property of the scientific method.
