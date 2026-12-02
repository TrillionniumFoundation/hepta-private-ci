# Two-row tied-embedding mechanism audit

This check was specified before the scientific submission. It consumes only the already scheduled four-template outputs of the unchanged frozen study. It never changes a candidate, uses an editor API, runs a model, adds examples, or repeats a failed execution.

Let C = {2505, 5097}. The published edit changes exactly these two rows of the input embedding matrix E, which is also the output projection. All transformer-block parameters and buffers are unchanged. Consider base and edited greedy generation with identical tokenization, prompt, decoding rules and first-index tie handling.

**Ideal-arithmetic necessary condition.** If the prompt and the common generated prefix contain no token in C, then every hidden state before the next output projection is identical in the two models. Every logit outside C is therefore identical. If the next greedy outputs differ, at least one of those two outputs belongs to C.

To prove the last statement, suppose both different winning tokens were outside C. Their logits and order within the unchanged subset are identical in both models. A fixed first-index tie rule selects the same maximum of that subset. Changing only the other two logits can either leave that winner in place or replace it by a member of C; it cannot replace it by a different member of the unchanged subset. This is a contradiction. The statement concerns the first divergence; once a changed-row token occurs in the common prefix, its two embeddings differ and the hidden-state premise no longer holds.

The original template includes the format tokens Input and Output, so the premise generally does not apply there. It can apply to the three other fixed templates. We record the actual input IDs, rather than assuming a textual substring implies a particular token ID. Per-sample histories end at the first EOS, including EOS, so batch-dependent padding after termination cannot create a spurious divergence.

The audit reports unchanged sequences, prompt exposure to C, first-divergence positions, common-prefix exposure, and whether either divergent token lies in C. A violation is reported as disagreement with the ideal structural prediction. It is not used to tune, choose another checkpoint, rerun a model, or infer manipulation. Actual floating-point equivalence of the hidden states and logits is not proved by token records alone. The complete parameter scope, allowed sparse rows and frozen execution semantics remain independently bound by the artifact audit.

This selected minimal example reconstructs two-row task-representation repair. It does not by itself reproduce every gated task-vector or broader in-context-learning construction in the paper. The original wording and three alternative wordings are all reported, including failures. No information-budget or construction-cost equality with the gradient comparator is claimed.
