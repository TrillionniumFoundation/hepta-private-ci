# Q2 failure-prefix counter interpretation
Applies to frozen model5619316db09fa2d7ae4e907d5b47ad8d66a55568, worker95345bc8eb7165ce2e390977aa8d938e9b7da862, packagea2f1e376b55cd88aa0a1b7d2e1423cfcbd10a59c and its unchanged source/requests.

`before_head_calls` and `after_head_calls` increment immediately before `model.head`; in a failed prefix they count entered call attempts, not necessarily successful returns.
`before_byte_decodes` and `after_byte_decodes` likewise increment before `codec.decode`; an exception can leave the attempted count one ahead of completed observations. The saved row arrays and complete files distinguish returned/recorded work.
`before_complete_logit_files`, `after_complete_logit_files` and `private_feature_files` increment only after the save callback has written and fully read back the complete block. `private_feature_views_constructed` records constructed in-memory rows, which can precede block publication.
The model's generic `counter_scope` text says 'completed operations'; that wording is too broad for the pre-call increments above. Preserve the frozen raw source and receipts and use these per-field definitions. Do not infer missing returned logits, successful decode, files or checkpoint bytes from attempted calls.
Full successful148-file inspection still requires152 before/152 after complete rows,8+8 complete logit files,8private files,3checkpoints and the original saved-word/actual-tree gates. This clarification changes no invocation, threshold, budget, source, request or acceptance.
ROOT reported the single normal Q2 job1a28f3178fa-774e-925e launched after its own staging/readback. This addendum neither observes its terminal nor authorizes a replay; actual final output remains pending ROOT.
Prepared from static source only. No H/model/codec/AST/candidate/ref operation was used.
