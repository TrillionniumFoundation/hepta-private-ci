# Independent review of native owner model residency

Reviewed canonical commit c3b6289468df220f76e9f46b3b66959f4eacbc09, parent f01e71275f83d212a88b37a416850e1d41435db0, tree 519e7c05661cf733871db3c04325fcd15812ce39. The complete three files were read from GitHub and their Git blob identities were checked. SOURCE_IDENTITY.json binds the exact reviewed UTF-8 content.

No blocking defect was found in the reviewed ownership, cancellation or lost-reply paths.

The public process-local model handle retains only private owner and slot Arc identities. The model and revalidation cache reside in the sole owner. Predict first checks the owner identity, locates the exact resident slot and removes that resident before asynchronous source checks. A source error, owner cancellation or failed subsequent admission check drops the removed resident. Only successful current validation followed by admission restores it.

No model mutex guard crosses an await. The already established synchronous learning-writer closures remain bounded and do not contain await. Weak slots retain allocation identity while present, so a stale handle cannot match a different allocation through address reuse. The resident set is bounded at 64 and pruned before and after commands when no strong slot handle remains.

A dropped Load reply releases the reply's strong slot; pruning immediately after send removes the unreachable resident. Cancellation of an awaiting producer does not cancel an already queued operation. Its request owns the handle until completion; after a lost response, unused resident entries become eligible for pruning. Owner cancellation uses the biased select in Predict and drops resident model bytes; a handle clone contains no cache to revive.

The actual modified integration fixture checks foreign-owner refusal, source revocation invalidation, a subsequent cloned handle failing as nonresident, historical publication ACK retention and owner shutdown refusal. This independent review did not rerun tests, perform capacity stress, or prove scheduler fairness. The owner's recorded 8-test and strict-lint evidence remains its own execution scope.

The separate A-to-B bridge has not been silently combined with this code. Its earlier 8-case gate used the original f01e owner epoch; a combined source epoch requires its own real gate.
