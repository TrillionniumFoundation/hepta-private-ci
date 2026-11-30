# Explicit installed-runtime binding for Circuit append

This change builds on the moment-validation continuation of PR #7310. It adds an explicit `router_update="append_runtime_bound"` path; it does not relabel historical unbound `batch` or `append` results.

## Original observation

An exact `e38ad835e161b5d1c93a2e17e969277c8c8ad5fb` probe retained an independently pinned append state, changed a temporary installed distribution's source bytes without changing its version, and successfully resumed. The already-existing runtime artifact verifier detected the drift, but the original append path did not bind it. The [original probe](original-probe.py) and [observation](original-counterexample.json) are retained. This used the original scripted Cell fixture, not neural forwards.

## Connected implementation

The new profile requires a full declared runtime manifest, its independent digest and a local material root. It checks actual installed RECORD-covered files for NumPy, Torch, Transformers, PEFT, Tokenizers and Safetensors. Portable execution identity additionally binds the interpreter version and executable bytes, the verifier source and that manifest. Resume requires the same binding and rejects silent upgrade, downgrade or repinning a different epoch.

The fit path checks before constructing models and before successful bundle/state publication. Observed search-time drift retains the attempt without a successful bundle. The bound Predictor requires its local root and checks before and after loading; failure after loading closes the Cells. Removing the binding fails the retained router execution commitment.

## Actual validation and limits

Eleven new controls plus four original append-bundle tests passed (**15/15**); see [the complete log](runtime-regression.log). After combination with the numeric repair, six selected modules ran **33 tests: 32 passed and one original CPU-tensor test skipped** because this local environment has no Torch. [Metadata](combined-tests.json), [complete log](combined-tests.log) and [final source identities](final-source.json) retain this distinction.

Original `just fmt` passed for the combined changed files. Python ASTs were preserved, and fatal-lint/whitespace checks passed. Following repository instructions, local tests were not rerun after final formatting. The existing integrity workflow discovers the new module and must test the committed bytes with its actual CPU tensor profile.

These controls use one temporary installed distribution to exercise binding behavior. They do not by themselves qualify all six real packages or an actual cold model load. A separate bounded real-runtime engineering observation must retain its own source, material, process and cost identities.

The generic manifest permits up to 32 MiB, but the complete append state still has its existing 8 MiB bound; the embedded manifest must fit that smaller total. The implementation refuses oversized publication. No storage limit was enlarged.

`runtime_closure_complete` remains false. RECORD coverage and interpreter hashing do not establish loaded module identity, all transitive imports, native shared-library mappings, drivers or host state; before/after checks cannot rule out every change-and-restore race. Runtime material must remain under owner control during execution. Predict does not rehash all dependencies on each call. No new learning benefit, end-to-end speedup, independent-user use, payment, consensus work or E1–E6 qualification is claimed.
