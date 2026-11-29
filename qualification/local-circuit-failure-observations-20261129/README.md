# Retain partial local Circuit training work

The local `training_graph` used by both ordinary and incremental router fitting
previously wrote its only result after both Cell callbacks and the final verifier
finished. A second-call exception therefore left an empty graph directory even
though the first call had returned. `BASELINE.json` records the pinned reproduction.

The same entry now writes a request and intent before each callback, retains its
raw return before identity or budget validation, and records the verifier intent
and original result. An exception preserves the traceback and separate attempted,
returned, retained, and unknown-outcome counts. If writing the failure record also
fails, the original exception carries that evidence-write error; exception notes
are added when supported, including compatibility with Python before 3.11.

Successful `RESULT.json` contents and final-slot answer selection are unchanged.
A failed incremental append leaves its parent state unchanged, produces no
completed bundle/resume record, and the existing output-directory guard refuses
redispatch. The source binding changes normally with this implementation: an old
router state is not silently relabeled as a state from the new execution epoch.

## Exact-source validation

The final, formatted source passed **21/21** selected tests with zero failures,
errors or skips in 13.822 seconds, on Python 3.12.14 and NumPy 2.3.5. This includes
eight failure/append controls and the thirteen original router, incremental-state
and bundle-entry controls. Source SHA256 values were unchanged after execution.
`FRESH_VALIDATION.json` and `FINAL_21_TESTS.log` bind the results and files.

The eight new controls cover second-Cell failure, invalid returned token counts,
verifier failure, unchanged successful results, failed intent persistence, a failed
failure archive, an exception without `add_note`, and original append-state/retry
behavior. All providers in these controls are scripted: zero neural generations,
no learned-model improvement, and no new independent-user observations are claimed.

`just fmt`, pinned Ruff 0.15.13 and `git diff --check` passed. Formatting preserved
the AST; the sole subsequent lint correction removed an unused test import. A
final combined execution resolves the earlier source-version gap. Python3.10
itself was not run; the no-`add_note` exception surface is exercised on Python3.12.

Earlier observations remain explicit. Seven initial controls passed before the
first execution environment was lost; those source files and the tool-returned
log were reconstructed with matching independently observed source hashes. The
then-running thirteen-test command and attempted neural probe have no terminal
evidence and remain UNKNOWN. On the restored environment, one invocation found
the previous Python environment missing and started zero tests. A fresh twenty-case
run and the subsequent eight-case compatibility run both passed. Their logs and
source identities are retained separately from the final twenty-one-case result.

The unchanged `.github/workflows/cell-experiments.yml` push/PR trigger covers these
paths. Its recursive unittest discovery includes the new module; full hosted
results for the published combined head are still required.

## Interpretation of failure evidence

An intent file records preparation; alone it does not prove dispatch or completion.
The attempted count is incremented immediately before entering the callback.
An exception without a return leaves that outcome unknown. A returned object
whose file could not be written is distinguishable by returned minus retained.
The files support readback after caught exceptions; no power-loss durability
guarantee or result after a killed process is asserted. Unknown work is not free
work, successful work, training authorization, or a useful-work reward.
