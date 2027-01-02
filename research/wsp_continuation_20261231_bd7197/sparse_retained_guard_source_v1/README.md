# Saved counterfactual sparse-dual check

This is a new **source-only** followup to the successful two-LP counterfactual run. It does not replay either LP. The only target work proposed is one exact common weighted identity, its original-budget near-mirror transfer, and a necessary signed12 negative-cost bound.

Read SPARSE_DUAL_AND_CONE_ZH.md, INPUT_BINDINGS.json and PROTOCOL.json first. All three private inputs are already saved and SHA-bound. The complete saved truth JSON is parsed, but only fixed TRAIN rows108/109 enter arithmetic; the source never uses exposed rows or creates candidates.

Entry:
- metadata: run_once.py --mode metadata --input-root ABS --output-root NEW_ABS
- approved check: run_once.py --mode run --input-root ABS --output-root NEW_ABS --admission ROOT_JSON --metadata-result ABS/METADATA.json

Root must first bind the actual interpreter/outer owner, preserve successful fresh metadata and issue an exact admission. The committed admission and request are false templates. A source review does not authorize execution.

The metadata entry hashes inputs without parsing scientific JSON and does not import sparse_identity.py. The check has no solver, primal KKT recheck, model, score, gradient, RNG or weight construction. All failure prefixes remain evidence. The actual outer exit is authoritative; TERMINAL is explicitly a pre-finalization snapshot.

The sparse support is sufficient, not an IIS or a set of individually necessary rows. Actual binary64/backend, F32 realization and full-trajectory NDU remain unqualified. Signed12 is not solved: its cheap upper bound either excludes under stated absolute-cost/guard conditions or leaves feasibility unknown.
