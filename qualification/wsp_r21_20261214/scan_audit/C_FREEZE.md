# Complete SCAN C selection, before the new final comparison

The original frozen collector exports for shards 6 and 7 have been recovered.
Both task artifacts identify CUDA Tesla T4 execution. The unchanged continuation
verifier accepted all eight shards, all 64 checkpoints and the original 48
candidate identities. They are 16 optimization trajectories, not 64 independent
random seeds. The original retention threshold and tie order are unchanged.

`selection_64.json` has SHA-256:

`0428edde92b08778a655dc505c83fea8c1e412ec6a8235af779f84c5aa2997b5`

`audit_64.json` has SHA-256:

`b36e27da68c6d135eee05f2a60b10c914b03e329e2def5b762814d7e0a33ffde`

The immutable selection must be committed and the remote ref verified before
the unchanged R20 `read_final.py` is invoked. The final reader separately hashes
all eight parameter archives, including the two empty archives, and verifies
every selected model, the original model and the freshly replayed direct model.
The local C verifier itself does not claim to have read those parameter archives.
The remote discovery record reports independent complete file-hash checks; the
final reader must repeat them at use time.

## C outcome

| Candidate family | Protected C choice | New correct / 2569 | Old correct / 1000 |
| --- | --- | ---: | ---: |
| 65 experiences, full network | original model | 0 | 997 |
| 65 experiences, 257 coordinates | learning rate 0.1, step 30 | 35 | 997 |
| 65 experiences + 1024 rules, full network | original model | 0 | 997 |
| 65 experiences + 1024 rules, 257 coordinates | learning rate 0.01, step 300 | 2482 | 997 |
| Published direct program | fixed 257-coordinate edit | 2565 | 997 |

The scalar-write-budget calculation finds 36 gradient checkpoints meeting the
old-task constraint. The complete direct edit dominates all 64 measured gradient
checkpoints in the three recorded quantities (new hits, old hits, changed
coordinates). This is a finite-grid validation result, not a universal optimizer
comparison or a total-compute comparison. Program discovery costs are unmeasured;
the published program uses grammar knowledge and unlabeled grammar forwards.

The new public-program replay changed 257 of 803,975 scalar parameters and exactly
reproduced child identity `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.
It used no new LLM discovery or gradient optimization. Its public grammar forwards
include old-F command inputs when constructing the bias, and may include new-F
inputs in printed diagnostics. This benchmark was already public and evaluated
by the authors and the earlier R18 study. The new final comparison therefore
must not be described as a new independently unseen test.

At this freeze, no invocation of the new comparison's R20 final reader or new
final-comparison metrics has occurred. Public test text has been restored for
identity verification. The narrower exposure statement is intentional; see
`PUBLIC_REPLAY_REVIEW.md` and `public_program_replay.json`.
