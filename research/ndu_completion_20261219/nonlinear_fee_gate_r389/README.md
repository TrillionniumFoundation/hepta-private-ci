# Saved nonlinear8: one-shot owner source

SOURCE_ONLY, NOT_DISPATCHED. The four runtime modules and three inputs are
unchanged copies. No candidate, owner, launcher, model, H or native workload
has run in this preparation. AST inspection is recorded separately.

The complete parent launcher RUN_ONCE.py is byte-identical to the executed
r388 nonlinear owner. All top-level owner helpers retain the same AST.
Only main, task text, and the input/result cap constants change. The complete
diff and parent originals are retained. The new entry is run_saved_fixed8.
The hand16 and original nonlinear solver are not materialized or called.

RUN_FREEZE binds eight source/contract files, three original inputs, and the
whole interpreter. Input reads are complete and capped at 2 MiB before use,
at the call, and after completion. The actual bytes passed to the entry have
fresh pins in inputs_used. Complete RESULT is separately capped at 2 MiB;
OS FSIZE remains 64 MiB. OUTPUT_BUDGET gives the independent fixed-menu bound.

Key: ndu-nonlinear-fee-gate-saved8-282018-r388-v1.
Execution root: /workspace/scratch/282018167c22/r388_saved_fee_gate8_execution_v1.
Outer capture root: the execution root plus _external.
Neither root has been created by this preparation. Root must materialize only
the listed files, verify all pins, fsync files and directories, then complete
source review before issuing the exact LAUNCH_REQUEST. Any failed or unknown
launch is retained and is not replayed under the same identity.

Eight saved-consumer entries and 24 packs are expected. The generated
ndu_gate workload is unexecuted. True decisions do not establish physical
model, cost, FP, native execution or deployment admissions.

The first inline static-preparation check rejected ast.literal_eval on the
source expression 64 << 20. This was before freeze/request creation and did
not execute a candidate. The observed failure is recorded separately.
PREPARE_STATIC_FREEZE.py uses exact AST-shape comparison for those fixed shift
expressions; its completed static receipt is not a numerical actual.
