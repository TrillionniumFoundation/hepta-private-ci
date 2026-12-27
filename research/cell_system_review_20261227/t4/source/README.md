# T4 v2 execution recovery and native call journal

The original v1 source and its failed Colab attempt remain immutable. The first
router intent used a 20-second outer execution timeout, below the frozen child
wall allowance. It reached a confirmed terminal timeout and the owned runtime
was released. No complete artifact was recovered; its native call count is
unknown, not zero. This v2 uses a 300-second outer execution limit around the
unchanged 240-second child limit and adds fsynced per-call intent/response logs.
The model, worlds, seeds, learning rates, horizons, update counts and HIA image
are unchanged. A fresh request identity identifies this disclosed attempt.

Two actual scalar calls and explicit Python failure/log-boundary controls are
run before freeze solely to validate the new journal. JOURNAL_CHECK.json records
that work and its costs; they are separate from the 9,216 planned training calls.
The new durable journal improves partial child evidence when the launcher can
collect it; it cannot recover artifacts from a lost outer runtime. An interrupted
intent does not prove whether the native call began or returned.

# T4 nonlinear NDU credit study

The source and protocol are frozen before any training or assessment.
Only the eighteen small exact-rational derivative checks are run before
freezing. See `PROTOCOL.json` for seeds, limits, endpoints and scope, and
`NDU_LEARNING_DERIVATION.md` for the derivative and arithmetic bounds.

The actual native image and its existing loading/oracle code are copied
byte-for-byte from T3. Its SHA256 is
`89f1f72ae942c163dc481579fb56ccaf75512ae69a81641d7c512f514d27f099`.
The full fixed-image refinement is in commit
`ba07f07097de1d64331057398fdab0dce1e9a08f`.

## Frozen execution

`python -B build_bundle.py` creates the source lock and standalone bounded
Colab source. Subsequent bundle builds reject changed source. Publish all
files, including the lock and generated source, before submitting
`cloud_entry_t4.py` through the authorized HeptaRuntime compute router.
The expected artifact is `hepta_t4_artifacts.tar.gz`.

The launcher checks every source member, executes a child with CPU,
address-space, file-size and wall limits, and retains stdout, stderr,
actual limits, partial results and failures. It does not silently retry.
The assessment generator runs only after all 96 fits are saved. The
expected number of native scalar calls is 9,216.

For replay use a fresh working directory; the launcher refuses to replace
an existing payload directory. Compare locked inputs, curves and numeric
results separately from environment, timing and process metadata.

## Evidence boundaries

This is a known two-state model with a nonlinear research aggregator.
Forward values and gradients use Python binary64; HIA executes each
scalar parameter delta. The production NDU aggregator, provider defaults,
authorization, evaluation trust and adoption state are unchanged. New
within-family assessment worlds are generated after fitting, but the
operator owns the generator; do not label them independent custody.

No statistical promotion threshold is applied to these exploratory
comparisons. Preserve every arm, seed and failure. Do not treat the
number of worlds, steps, cells or native calls as independent samples of
real-world agent capability or RSI.
