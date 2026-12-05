# What can be replayed from this compact archive

## Offline byte and arithmetic verification

Run `python3 verify_archive.py` in this directory. It requires only the standard library and reads files locally. It verifies the manifest, lossless result decompression, proposal identities inside the original transport, exact Fraction means and factorial contrasts, the LL control, and source/binary bindings. It does not rerun a network or assert that it has independently replayed all 116,860 candidate-state traces.

## Actual complete native and independent execution

The executed sources are `execution/run_native_v3.py` and `execution/independent_readback_v3.py`, sealed by `execution/EXECUTION_PLAN_v3.json`. The native reader source is `reader/FORMATTED_SOURCE.tar.gz`; its 16 files are bound by `reader/build_v2/FORMATTED_SOURCE_FREEZE.json`. Original candidate construction, all input files and the pre-format staging are retained as 116 byte-identical `source_members/` files. `python3 reconstruct_sources.py --output /new/empty/path` restores the original files and, on the qualified compression runtime, the exact historical `source_inputs.tar.xz`. **Do not confuse the prepared source inside that original transport with the actual formatted compiled-source archive.**

Original durable root:

    /home/qian-qi/work/wsp-physics-factorial-train64-20261205-v1

Earlier fixed trained-policy feature source:

    /home/qian-qi/.local/state/wsp-train64-features-20261204-v3

The original runner deliberately uses exclusive execution directories; do not run it over an existing result directory. Its plans also bind original absolute paths and binary identity. A fresh scientific rerun needs a new execution identity, a separate destination, explicitly rebound paths/build receipt, and its own preserved plan/receipt. It must not overwrite or masquerade as the existing run.

The independent readback was already executed once against every pinned native request/response and earlier baseline trace. Replaying that complete check requires the 642 ROG raw evidence files plus the earlier extraction inputs listed in `results/independent.RESULT.json.gz` under `input_pins`. This PR carries a size/SHA manifest, not those 226.5 MB of streams. It therefore supports offline archival and arithmetic review without claiming self-contained offline full-forward replay. Original inputs/results are preserved on the user's persistent research host.

## Mathematical scope

The reference probability enclosures were qualified before this experiment. The independent checker treats their actual F64 endpoints as exact dyadic rationals, enforces the probability-simplex constraint, and uses a dual-breakpoint implementation for exact expectation extrema. It recomputes full DAG values and coupled differences from actual actions. It independently folds the actual F64 hidden48 vector through the protected output head and checks all score/action words, but does not reimplement the complete encoder.

The reported native containment and negative-count dominance tests are sufficient gates chosen for this experiment. They are not universal axioms for arbitrary differently tightened interval algorithms. No tolerance or coverage gate was relaxed after seeing the results.
