# Independent review of the frozen fit53 eight-arm experiment

## Review verdict and scope

**The retained evidence supports a single globally fixed weight artifact per arm and a complete fresh-state Actor evaluation. No test-world-specific weight fitting or candidate reselection was found.** Exact and projected-gradient editing have identical retained test actions and policy values in this run. This supports numerical equivalence in the tested last-layer problem, not superiority of direct editing over general neural-network training.

This review inspected frozen source, protocol, receipts, retained candidate arrays and summary evidence. It did **not** execute the model, reconstruct worlds, draw entropy, change weights or seeds, or contact a remote host. The coordinator's separate retained-output verification was read as evidence; this reviewer did not repeat its full-array comparison.

## Checks that passed

- `test()` verifies the 23 frozen file identities, loads the frozen deltas, constructs the eight model dictionaries once and checks each complete model's canonical SHA **before** requesting test entropy. The world loop only prepares the declared graph and scores those same dictionaries.
- `model_with_delta()` permits only the global 4-by-49 last-layer update, restores those fields and checks the rest of the checkpoint for exact equality. The editable space has 196 scalars. The neural network alone has **4,324** scalars: 48×85 + 48 + 4×48 + 4.
- `score()` invokes the pinned original `NumpyPolicy.predict(public,state)` on every enumerated state and arm. That method recomputes representation, hidden tanh, the complete output head, sigmoid and six-action scores. Training hidden features are used for the supervised fit; they do not substitute for test Actor execution.
- The state enumerator traverses every legal continuation and aborts at its declared cap. The evaluator validates every legal edge, nonnegative probability/fee and strictly increasing tick before recurrence. Both fixed laws are recomputed on each fresh world's complete state graph.
- Saved train/validation entropy timestamps are 2026-12-17 **14:28:23.133404 / 14:28:23.133672 UTC**. Candidate freeze is **14:29:05.562236 UTC**; test entropy is **14:29:06.252709 UTC**. The frozen file hashes and all eight retained delta hashes match. These are retained process records and content checks, not a cryptographic attestation of time.
- There are 16 train worlds, 16 validation worlds and **32 test worlds**: 16 IID and 16 OOD test worlds. The test states sum to 14,885. The recorded 119,080 Actor calls equal 8×14,885; 238,160 policy-value updates equal 2×8×14,885. Prepare plus test records report 359,364 Actor calls in total.
- Root's retained-output verification reports zero exact-versus-gradient action differences and zero value differences under either law on all 14,885 test states. Maximum retained Q difference is 4.44e-16 and belief difference is 2.22e-16. Independently reading the frozen deltas gives maximum weight difference 1.65e-17.

## Required interpretation limits

1. **Eight named arms are seven distinct weight artifacts.** The validation gate passed, so `exact_validation_gated` and `exact_raw` have identical weights. They are not independent positive results. The Q-only and Belief-only arms are coordinate ablations of the selected exact edit, without additional selection.
2. **“OOD” is the original checkpoint task's domain label.** The editor itself receives eight worlds from that domain in training and eight more in validation. Its 16 OOD test worlds are fresh holdout schedules from that same declared domain, not a distribution unseen by the editor.
3. **The matched comparison is restricted.** Exact and projected gradient use the same 196-dimensional editable space, probes, frozen-hidden supervised quadratic, eight lambdas and Frobenius radius. They receive the same eight validation candidate checks per family, each evaluated on the same 16 validation worlds. This is not equality of total wall time, CPU/FLOP cost, LLM reasoning/search budget, or full-model training budget. The upstream nullspace method has a different disclosed surrogate. Training targets use the stored-table law; candidate selection consults both validation laws, so the independent law was not hidden throughout model selection.
4. **“Exact” has two different scopes.** The weight solver uses floating-point eigendecomposition and a numerical KKT check; its selected lambda is 1, inactive radius multiplier is 0, and KKT residual is 7.64e-17. The value recurrence uses exact rational arithmetic **after** normalizing the stored binary64 transition rows. Neither implies exact real-valued physical probabilities, a globally optimal nonlinear Actor, or a general NDU optimum.
5. **The validation gate is descriptive.** It checks that four validation cell means are positive. It is not the native statistical NDU admission gate and does not guarantee every state or world improves. Test results explicitly set `ndu_acceptance_claim=false`. The exact edit's OOD test mean delta is negative under both laws; all-state regressions remain.
6. **No quality advantage over gradient was observed.** Both selected the same lambda and report supervised objective 0.0905881956332451. Their test actions and policy values coincide. A faster local quadratic solver cannot be described as a demonstrated model-quality improvement over the gradient comparator.
7. **Reproducibility and freshness have bounded scope.** The pinned 3,376-signature catalogue and all current partitions are checked; unknown external histories are not excluded. Fresh schedule sampling is distinct from independent market data or real trading returns. All results are local CPU fallback results, not successful Colab science.

## Timing and accounting precision

This one run reports 42.601 s inside the prepare process and 23.308 s inside the test process. The outer wrapper reports 43.424 s for the prepare subprocess, 23.722 s for the test subprocess and **68.043 s total**, including wrapper/import/archive overhead. These are different measurement boundaries and should not be substituted for one another.

Summed fitting timers over the eight candidates are approximately **0.0164 s exact** and **0.1709 s projected gradient**. Those numbers measure fitting sections only. Shared feature/graph construction is outside those sections; the gradient step size reuses eigenvalues computed in the exact section. Single-run millisecond timers do not establish a stable end-to-end speedup, compute savings for the whole research workflow, or LLM-budget savings.

A concrete accounting limitation remains: `Runner.self.cost` records source/context load counters but is not serialized into the final receipts; `world["preparation"]` timing is computed but not retained in the result rows. Aggregate process timing includes these activities, but the promised fine-grained source/context/graph time breakdown is incomplete. Correct the performance wording; do not alter frozen evidence or rerun the holdout to fill this reporting gap.

## Reviewed identities

| File | SHA-256 |
| --- | --- |
| run_experiment.py | 216eb7c6b3db086ac328823103dc96f594900d2919d7ddebf17168e80cb29964 |
| PROTOCOL_FROZEN.json | d0b4157de4a61f76666688727ba96c1de401ceec5ae01d7addddca5bb58411aa |
| CANDIDATES_FROZEN.json | eccc8b5dfed732390e892c868f1bc3c3f0c3dd49d4f64e7e0640fcb4ec1decd8 |
| TEST_RESULTS.json | b436ca3250b379f8f6a6bb1b96f98c781c5c6c9f4b7134afcf2a72028d6b59a2 |
| FRESH_OUTPUT_VERIFICATION.json | ea8f35adca4f87d93ae0b05e68b70ce9592e1270485d1a205bca9d35e7f1fd80 |

Scientific files were read from `/tmp/wsp77ebb_fallback/fit53_fresh64`. Root's verification was read from `/workspace/scratch/77ebb15844ef/integration/FRESH_OUTPUT_VERIFICATION.json`. This review introduces no new experiment or scientific result.

