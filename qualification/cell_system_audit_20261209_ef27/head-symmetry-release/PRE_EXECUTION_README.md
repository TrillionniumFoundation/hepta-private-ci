# Frozen head-clone release mechanism experiment

This package tests one narrowly defined question on the actual Hepta GRU numerical source: can a deterministic `JE=0` outgoing perturbation preserve initial embedded-state logits and then produce task-dependent **head clone** differentiation through one original source Adam step? It does not test retention, utility, new identifiable function classes, recurrent capacity, seven-role benefit or RSI.

The original proposal `protocol.json` (SHA256 `37749921b59faabeb2e461954fb8815058053b1de48e7068245dc0603408deae`), its derivation (`0894d8bd625ba2a5e80daa5968b62b6f5df529774f264de2ae3521574ec9bf7c`) and `REGISTRATION.json` are unchanged. Their “not packaged” state describes the time of registration. `EXECUTION_PLAN.json` separately records root authorization to package after the preceding widening v2 worker and independent 4,015-check artifact verification passed. No model execution has been performed locally while preparing this package.

## Source and environment

Five exact files are projected from commit `60f4d38498221be8083edd5e7ab19b8c7fcc8de8`: the original PRED-1 package initializer and `models.py`, original `hepta_ci_exec.py`, Python support metadata and NumPy requirement. Git commit/tree/blob membership and whole-file SHA256 hashes are embedded. This is a source projection; `source_control_commit` is null and no `.git` directory is fabricated.

The scientific worker imports the original `Model`; it does not modify the numerical source or bypass a CI guard. The launcher reuses only the original executor's generic `execute_logged` function. These records use an independent research schema and confer **no CI approval, merge or adoption authority**. Python must be at least 3.10 and NumPy must already be provisioned. Both actual versions are recorded. NumPy other than the repository pin 2.3.5 is explicitly a cross-version numerical observation, not repository CI qualification. No packages are installed or downloaded.

## Fixed fixture, arms and accounting

One GRU fixture: seed 41, input/action/output dimensions 3/2/3, recurrent and head hidden widths 4→8. The readout is explicitly set to the preregistered cold mechanism fixture. This is not an already trained readout preservation experiment. All original moments and step counters start at zero. There are five arms: active-zero, active-effective, active-public, balanced-zero, balanced-effective. Each receives exactly one original `Model.fit_step`, with the original default learning rate .003 and clip 5.

The positive arm uses a zero-sum outgoing perturbation in the softmax-effective subspace. A public softmax direction tests individual cancellation; the balanced-label arm tests nonzero individual gradients that cancel over the two-example batch. The positive gates use the after-update parameters **after subtracting the fixed E**, plus actual head bias and empty-history/zero-action activation differences. Merely inserting E is not counted as learned differentiation. The protocol leaves recurrent clones symmetric.

| Count | Planned value | Meaning |
| --- | ---: | --- |
| Physical Adam updates | 5 | One per arm, no warm steps or carrier |
| Complete source BPTT | 12 | Five archived batch calls, five nested recomputations in fit_step, two single-example calls |
| Direct BPTT entries | 7 | The calls log omits nested entries |
| Direct source `_head` | 71 | 66 probes plus five batch-cache checks |
| Complete source `_head` | 83 | Direct 71 plus 12 inside source BPTT |
| Complete coarsened loss calls | 17 | Five direct analytic-delta calls plus 12 inside BPTT |
| Direct `observe` | 99 | Eleven pre/post model snapshots, prefixes 0/3/6, state reused across two actions |
| Complete recurrence `_step` | 171 | 99 inside observe plus 12 × six-event BPTT forwards |
| Source constructors | 2 | One narrow parent and one wide base; arms are disclosed deep copies |
| Independent scientific task samples | 0 | These are mechanism checks, not task-level efficacy samples |

Nested counts are derived from the unchanged source control flow and the all-returned explicit call ledger; they are not independently instrumented nested hooks. No source model is monkey-patched. The independent verifier also checks the fixed complete counts.

## Run and preserve failures

Only the root task dispatches remote computation. The self-contained `source.py` needs no repository clone. The default artifacts are `head-symmetry-release-attempt/` and `head-symmetry-release-results.tar.gz`.

```bash
python3 source.py
```

Normal explicit `--attempt` and `--artifact` arguments remain usable. The entry normalizer strips only a leading path that resolves to this very source file, matching the HeptaRuntime runner's supplied argument. Other unknown arguments are rejected. Entry/parser failures are captured in a fresh `head-symmetry-entry-failure-*` directory, with original stdout/stderr, launcher bytes, error and RESULT. Its tar uses the default results filename when available, so ordinary collection can recover entry failures; an existing artifact is preserved and a unique fallback tar is announced instead. Scientific worker failures preserve partial arrays, ledger, stdout and RESULT; a dispatched but interrupted worker is never reported as zero model work merely because final counters are missing.

The worker timeout is 30 seconds on one CPU, not a required runtime duration. Time is separately recorded for worker processing, launcher wall and reaped child CPU. Do not add nested worker process time to launcher-plus-reaped-child CPU.

## Independent artifact verification

```bash
python3 verify_artifacts.py /path/to/head-symmetry-release-attempt \
  --report /path/outside/attempt/NEW_VERIFICATION.json
```

This verifier never imports or runs the product model. It checks exact source/Git proofs and frozen protocol hashes; all input and archived arrays are finite; independent gather/scatter reconstruction of T and its image residual; categorical loss and head gradients from archived source caches; all five updates via 70-digit Decimal clipping/Adam arithmetic; and parameter-based finite-horizon drift bounds, including actual state/activation intermediate differences. It checks every `saved_loss_matches_fit` field and original step counters. It does not independently rederive recurrent BPTT or infer task utility from clone differences.

Worker success and independent verifier success are both required. A failed eligibility check is retained without changing the seed, direction, amplitude, tolerance, inputs or step budget. All before/after arrays and fixed negative controls remain in the archive. Product integration, if later pursued, must separately preserve legacy config hashes and formal repository checks.
