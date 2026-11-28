# Incremental graph-router fitting

`scripts/cell_experiments/online_v4/circuit_router_online.py` adds an opt-in
append path to the existing two-slot graph router. Each new A record executes
the original graph runner and verifier. The previous graph outcomes remain in
a pinned state, so the old A records do not call the providers or verifiers
again. The existing `fit_router`, bundle consumers, authorization owners and
adoption gates are unchanged.

The new entry returns the cumulative `FrozenRouter`, a measured report and the
next state. A caller routes with that returned router and retains its state
digest independently. `ONLINE_ROUTER.json` contains the cumulative result;
`batch/ROUTER.json` contains only the latest batch's original fit. A restart
passes the decoded `STATE.json` and its independently retained digest through
`previous_state` and `expected_state_digest`.

## Objective and state

The coefficients minimize the original sum of squared graph-utility errors
plus one global ridge penalty. The bias is regularized exactly as in the
original implementation. Features use the original per-prompt normalization;
there is no population normalization to refit. Rank-one RLS updates the
coefficients and inverse curvature while unregularized Gram, RHS and `yTy`
retain an independently checkable objective. Numerical residual checks can
trigger an explicitly reported direct solve.

The append contract freezes the complete existing RouterPlan, ordered graphs,
Cell identities, token budget, execution profile and the source bytes of the
original fitting module and the new module. The external execution binding
still owns the generator, tokenizer and wider runtime identity; this change
does not automatically hash that complete runtime. Duplicate or replaced task
and record IDs, non-training inputs, incompatible contracts and damaged states
fail before any new provider call. Existing results remain readable on refusal.
The original 4,096-row research bound also applies to the cumulative state.

## Executed results

The five new tests and all four original router tests passed: **9 tests, zero
failures or skips**, in 13.524 seconds including the invocation. At every prefix,
the new coefficients matched both the original full fit and an independent
augmented least-squares oracle. JSON state restoration was exercised between
updates and subsequent routing used the cumulative coefficients.

The separate fixed-protocol benchmark compared four append rounds with four
complete prefix refits. Both used the original repository business verifier
and explicitly scripted Cell outputs:

| Measured prefix work | Incremental | Refit all previous A |
| --- | ---: | ---: |
| Provider callbacks | 16 | 40 |
| Fit-call wall time | 1.820344 s | 4.602630 s |
| Self CPU | 0.060377 s | 0.137623 s |
| Waited verifier-child CPU | 1.685918 s | 4.304202 s |

The observed wall-time ratio is 2.5284. These timings include each complete
fit API call and its output writes. They exclude interpreter startup/imports,
the caller's subsequent STATE.json read/JSON decoding, and post-fit route
comparisons. The benchmark's complete outer invocation took 6.758538 seconds.
The savings arise from retaining historical utilities and avoiding repeated
graph/verifier work. This does not establish that RLS is faster than solving
the same cached observations in a batch, or faster than BP.

Two exact historical engineering cases from the SHA-pinned
`ROUTER_CONTROL.zip` also matched the original fit. Their single-batch append
path was slower: approximately 8.895 versus 5.381 ms and 8.557 versus 4.943 ms.
Both old cases reuse the same task ID; appending the second was correctly
refused without a callback. Their identities were kept intact. Historical
outputs were read back, with **zero new neural-model forward calls**.

Independent review reconstructed all six saved prefix systems from original
request/result/utility records without importing the new router code. It
verified the sufficient statistics, inverse, state ancestry, digests, counters
and coefficients; the maximum difference from independent least squares was
`3.89e-16`. The maximum difference from the original batch fit was `3.33e-16`.

## Reproduction and scope

Run `PYTHONPATH=scripts python -m unittest
cell_experiments.online_v4.test_circuit_router_online
cell_experiments.online_v4.test_circuit_router -v` for the controls. Run
`python qualification/router-online-20261128/benchmark.py NEW_OUTPUT` for the
prefix benchmark and exact historical compatibility check. NumPy is required.

The original scoped `just fmt` passed. The two new script files retained equal
ASTs after formatting. The qualification runner was separately formatted with
the locked Ruff; an unused import was removed. Tests were not rerun after
formatting. The raw archive retains the actual execution source, both complete
logs, protocol, every benchmark output, format records and independent review.
Source-byte binding intentionally invalidates a saved state after a source
revision, including formatting; new runs produce their own current-state pins.

This is an engineering implementation of online router fitting on fixed Cell
and graph versions. It neither trains Cell weights nor demonstrates a learned
graph outperforming a fixed graph, independent-user transfer, new foundation
model capabilities, production enrollment, Chain adoption or payment. For
stochastic generators, numerical equivalence refers to the same retained
realized utilities; fresh resampling can produce a different dataset.
