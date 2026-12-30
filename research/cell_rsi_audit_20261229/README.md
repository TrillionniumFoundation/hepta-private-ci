# Cell RSI audit and executable boundary repairs

Date: 2026-12-29 (America/New_York).

The complete tree inventory is frozen at `2b59076f64d65e5068fddbbae5590b07c517368f`.
The nine-commit, 42-path main increment through
`07111fcb2be4c72dd75695acb45d32dd5958f318` and the subsequent 43-commit, 308-path
increment through `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4` are reviewed separately.
A further nine-commit, 52-path increment through
`4e0379b3f92693ddd21eb90363f334ccbe3b2c02` adds probability calibration and
first-passage/reset results. None of these increments changes any of the nine
production/test files repaired here. New executions below are separate from
historical results inspected in the repository.

## Findings and navigation

- [SEVEN_CELL_SOURCE_MAP.md](SEVEN_CELL_SOURCE_MAP.md): seven families, eleven
  roles, seventeen bindings, concrete kernels and ordinary-host call sites.
- [LATEST_MAIN_DELTA.md](LATEST_MAIN_DELTA.md): actual HX gain admission, natural
  byte learning, negative baseline comparisons and WSP reachability evidence.
- [MAIN_14f_REVIEW.md](MAIN_14f_REVIEW.md): finite memory theory, persistent content context,
  new native HIA profiles and actual CI failure scope.
- [MAIN_4e0379_REVIEW.md](MAIN_4e0379_REVIEW.md): probability-coordinate repair,
  first-passage/reset law, Mills hardening and the remaining process-identity mapping.
- [RESEARCH_PLAN.md](RESEARCH_PLAN.md): stem selection, seven-family mechanisms,
  HIA dependencies and falsifiable recursive-improvement experiments.
- [HIA_CELL_OPERATORS.md](HIA_CELL_OPERATORS.md): proposed bounded input/state/output,
  owner, numerical profile, replay and task-acceptance contracts for each family.
- `MODULE_SURFACE.json`: forty canonical module roots and source coverage.
- `inventory/SUMMARY.json`: 29,279 tracked entries, 28,390 scanned text files,
  889 binary/large entries, 3,777 matching texts and 6,323 remote heads.
- `MAIN_INCREMENT.json`: exact identities of the 42 subsequent paths; the
  first resulting main contains 29,321 entries. `MAIN_INCREMENT_14f3088.json`
  records the full next increment and its 29,627-entry tree.
  `MAIN_INCREMENT_4e0379.json` records the final reviewed 29,679-entry tree.

The inventory is complete file coverage and a bounded text scan. It does not
claim line-by-line review of every file or the contents of every remote branch.
Reassemble `TRACKED_FILES.jsonl.gz.part*` in the order specified by
`inventory/TRACKED_FILES_MANIFEST.json`; verify length and SHA256 before decoding.
Each part stays below the existing 500 KiB changed-blob policy.

## Production repairs

| Repair | Actual defect and resulting behavior |
| --- | --- |
| Typed sequence Worker | Existing population/owner kernels were generic, but dispatch, prepared validation, input encoding and recovery fixed the real Worker path to Sparse. The new `*_with_kernel` methods preserve K throughout; original Sparse methods remain wrappers, including explicit `<W>` callers. |
| Readout diagnostics | Finite inputs could yield an infinite condition number. Nonrepresentable diagnostics are explicitly rejected without silently changing retained rank. |
| Residual addition | Two valid finite leaf residuals could overflow during merge/objective evaluation. The shared checked sum now reports ValueError. |
| DirectProgram provenance | The constructor still pinned the previous model after a stable-duration integration change. The explicit `stable_duration_affine_v2` consumer identity preserves original provenance and requires fresh execution; old-source checkpoints do not acquire new-source qualification. |

The Worker change preserves original control/owner/request/clock/WAL checks.
It does not introduce a default Agentd cell provider, change learning authority,
install a production HCSN kernel, or claim general RSI. The readout's identity
includes reader/input source bytes: new builds require their own profile and
frozen model definition; old journals retain their original identity.

## Worker verification and first source publication

The nine production/test files were pushed in commit
`5f642fb41097c3b2eb5147a53e3eaa33b7f8d849` in
[PR #8852](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8852).
The eight bridge cases passed, including nonzero Q61 low bits and no new issuer
contact on recovery. The full crate first run passed 188 of 189 cases; the
remaining existing Agentd case needed a source-built Codex CLI and then passed
on its exact rerun. All 189 unique cases have successful coverage. These
stages are not rewritten as a single all-green full run.

[worker_bridge_validation/README.md](worker_bridge_validation/README.md) records
the original compile failures, actual WAL execution and same-process reopen
boundary. Fix/fmt succeeded; reader/input source identities did not change after
testing. Bridge/test formatting changed, and tests were not rerun afterward,
as required by AGENTS.md. No final binary identity is inferred.

## Actual numerical verification

Through installed HeptaRuntime, a real Colab CPU job executed 39 tests with
zero failures, errors or skips: observable readout 10, mergeable readout 12,
DirectProgram 4, qualification 9 and long-duration 4. This includes independent
RK4/matrix-exponential/derivative checks and actual saved-head installation and
rollback. The 81-file, 753,852-byte source manifest matched before and after.

The request was collected and its owned runtime released, each submitted once.
An initial busy-account plan was rejected before any task record; the same
request was subsequently bound to the available account. No GPU was allocated.
Raw results and public lifecycle evidence are under `evidence/cloud_numerics/`.

Local 35-test results (32 passed, 3 missing-Torch skips) overlap this cloud run;
they are not additional independent experiments. The 37 existing cell-graph
Python tests also passed, covering reference logic rather than full native HIA.

### Fixed-HX common lowpass norm

Main at `14f3088db850d9e957c0adb6a6f9bb6471dfc3f4` already includes the general
finite-bank lowpass/raw comparison gate and a separate regeneration argument.
The earlier missing-memory-document finding applies only to the `07111f` snapshot.
The new [common-norm adapter](../hcsn_continuation_20261229_r2/JOINT_LOWPASS_COMMON_NORM_ZH.md)
binds that theory to the actual fixed HX column budget and lossless binary64
inputs. At fixed rates and per-cell normalized mixing, it constructs one
strictly positive weighted norm for every admitted W, including zero mixing
coefficients and zero columns. The full-state decay decreases with slow memory
rates; the readiness-only rate cannot be reused for the joint process.

The first nine tests missed three NumPy input conversion defects. Those sources,
results and independent failure examples remain preserved. Corrected v2 passed
15 local tests with zero skips, including input/shape boundaries and one positive
shared-bank acceptance cross-check with the fixed upstream `compile_margin`.
See `evidence/joint_lowpass/local_v2/` and the separate v2 payload manifest.
The upstream 5,040 checks were not rerun. This does not install a production
HCSN memory path or qualify raw theta feedback, native HIA, learning or RSI.

## Runtime source repair

The separate [hepta-runtime PR #761](https://github.com/TrillionniumFoundation/hepta-runtime/pull/761)
preserves typed provider failure facts while excluding arbitrary error text,
URLs and credentials. Original source plus the four new regressions produced
three errors; the updated full router suite passed all 50 tests. Evidence is
under `evidence/runtime_router/`. This source publication does not replace the
running provider or HIA installation.

## Open integration and research work

Current source already has typed updates, InferenceOnly rejection and exact
bare-Temporal-V2 split/genesis/parent fencing. Remaining work includes ordinary
Agentd composition, a persistent HCSN kernel, role/mixed/HCSN migration and real
routing cutover, specialized learning/credit, successor adoption, native
borrowed-loop refinement, and independent multi-generation net benefit.

Development docs pass. Strict module registration still reports the single
unbound `codex-hepta-compiled-use` experimental scaffold. Its product caller and
execution owner are not defined; assigning a convenient owner to make the
check green would not resolve the architectural gap. Detailed evidence is in
`evidence/registry/`.

No elapsed-time claim, long dummy experiment or scheduled continuation is used
as evidence of RSI. The experiment plan measures future task quality, retention
and the improvement procedure itself, including search and execution cost.

## Independent joint-lowpass cloud execution

The frozen v2 adapter ran independently on Colab CPU: 15 passed, zero failures,
errors or skips. All six source/protocol files (35,793 bytes) matched before and
after. The 0.078-second test run is recorded separately from the 0.435888-second
script including preflight. The request was collected and its owned runtime
released, with one run and one release submission. Raw output and public
lifecycle/source evidence are in `evidence/joint_lowpass/colab_v2/`.

Local and cloud executions cover the same fifteen test methods, not thirty
independent scientific cases. The earlier nine-test v1 result and the three
independently found input defects remain preserved.

## Linear-edit result semantics

Independent review found that the illustrative projected-edit helper classified
a zero residual as either blocked or edited. The v1 script and original 80/20
random-grid results remain unchanged. The new explicit `already_satisfied`
branch returns zero update and no improvement credit. Five exact deterministic
boundaries passed on v2; v1 failed the two zero-residual cases. This targeted
check did not rerun the original random grid or edit a trained model. See
`evidence/protected_cell_edit_semantics_v2.json`.

The regeneration document also now clarifies that its displayed bound of one
is normalized by the diameter; the original two-cell metric has diameter four.
No model, proof constant or experimental result was changed by that wording fix.
