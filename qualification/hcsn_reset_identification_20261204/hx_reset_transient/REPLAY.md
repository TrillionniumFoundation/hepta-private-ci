# Reproduce without overwriting frozen inputs

Keep `hx_reset_transient/` and the frozen `hx_reset_bridge/` as sibling directories. The bridge supplies its exact source snapshot, study module, source manifest, protocol, and frozen results containing the learned weights. The archived `legacy_source/transient.py` is sufficient; the larger historical repository is not required at runtime.

Python dependencies: NumPy and SciPy. New scripts contain no `from __future__` import.

From the transient directory, choose a new output path and run:

```bash
export HCSN_TRANSIENT_OUTPUT_DIR=/tmp/hcsn_reset_transient_replay
OPENBLAS_NUM_THREADS=1 python study.py
OPENBLAS_NUM_THREADS=1 python refinement.py
OPENBLAS_NUM_THREADS=1 python verify.py
```

Use a fresh output directory for an independent replay. The first script intentionally reports `all_numerical_checks_pass: false`, preserving the original early-count approximation failures. The refinement should report all nine gates true; the independent verifier should report all seven checks true and all three finite-count Fano comparisons true.

The refinement manifest authenticates the archived initial results and initial script as inputs. Its fresh numerical outputs go to `HCSN_TRANSIENT_OUTPUT_DIR`; this prevents timing metadata from a rerun from invalidating the frozen input evidence. Both sets of arrays are read from that output directory by `verify.py`. Runtime measurements may change and are not training-speed claims.

For full evidence, retain both protocols and manifests, three scripts, three JSON result files, two NPZ arrays, this report and replay note, and the exact legacy module. The `diagnostics/` copies preserve the first executions before an output-directory routing fix; that fix changed no mathematical result. The original bridge remains a separate frozen deliverable.
