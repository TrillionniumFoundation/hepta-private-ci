# Actual m=1 budget candidate: one native preview and recovery

The predeclared `direct_m1` candidate was applied once to a private HIA parameter
image, read back byte-for-byte, and restored once to the complete original source.
The source checkpoint on disk was unchanged. The existing `preview_once.py` was
executed without modification; its one-shot attempt and result files prevent a
second application through that entry point.

This completes the previously pending actual-budget native-preview task. The
candidate was fixed to m=1 before reading candidate quality results. No C/F-based
selection or second native application was performed.

## Observed native result

| Check | Result |
| --- | --- |
| Candidate | `direct_m1` |
| Private native applications / restorations | 1 / 1 |
| Changed F32 words | 768, both bit and numeric differences |
| Allowed tensor | `model.scorer.3.A`, indices `[0,768)` |
| Protected F32 words | 1,611, zero changes |
| Literal header prefix | All 472 bytes unchanged |
| Native forward-copy / reverse status | 0 / 0, complete 64-bit ABI values |
| Recovered private image | Exact original source SHA-256 |
| Source file after completion | Exact original source SHA-256 |
| Native transaction wall time | 0.005081724 seconds |
| Production admission | false |

The native forward operation is **parameter copying**, not neural-network
inference. This single invocation did not recompute logits, full-model norms,
quality, trading outcomes or NDU.

## Separate full-profile evidence

The actual budget pipeline independently produced and checked the same candidate
using the pinned trainer's full effective-parent norm implementation. Its report
is authenticated by SHA-256 and bound to this preview's exact candidate SHA.

| Constraint | Actual pinned norm report | Limit |
| --- | ---: | ---: |
| `scorer.1` relative L2 | 0.00030844949277052493 | 0.005 |
| `scorer.3` relative L2 | 0.004999498270481808 | 0.005 |
| `act_head.2` relative L2 | 0.001662790762447248 | 0.005 |
| Global relative L2 | 0.00033338185109073825 | 0.0025 |

All of these parameter constraints pass. The denominator is the actual complete
configured-parent F32 merged matrix, including base weights. The separate
verification process reports matching exact squared-norm integers and matching
effective-output bits. The fixed layers are included in the global sum.

`bind_result.py` authenticates the source, candidate, unchanged preview script,
attempt, native result, complete public report and its predeclared m=1 entry. It
rechecks the three layer inequalities and global inequality with the reported
exact integers at a common scale of `2^298`. It also independently checks the
literal header, finite F32 values, exact allowed coordinate set and protected
bytes. This binding is **not** a second reconstruction of full norms from base
weights and does not invoke HIA or perform another forward pass.

Model-forward and full-profile evidence come from the original budget pipeline;
private application/readback/recovery evidence comes from `preview_once.py`.
They are separate executions joined by the exact candidate identity. A passing
budget and byte preview do not establish model-quality improvement, an end-to-end
NDU gate or permission to deploy. The result retains `production_admission=false`
and `quality_evaluated=false`.

## Identity chain

| Artifact | SHA-256 |
| --- | --- |
| Original source | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| Predeclared actual m=1 candidate | `b108884bf1d49f80108be2beb8125babba8a38221735f2cf22a723e7d2bf625b` |
| Separate complete budget report | `dad27765159a3cf52d84ccb9f84bd5058302124bd1dd24bfa891d4db3ca93d55` |
| Budget experiment lock | `9a6f4cbbf374577e73db9dd58465d17bd93ba9b7f2d6deac5c705b2ad5cf29e1` |
| Unchanged preview script | `34edc37811feb98ff1cedb8b39352449182d9b48dd26647738b615d02254491c` |
| One-shot attempt | `2adaea02c46492281f385fb034dcbd7644d61fe7ea4766f389d5993bcdd775c6` |
| Native result | `bc4165e4ab47cd2df8f1d569c55510cbf493cca7bccd902554f0506f7f4883b0` |
| Cross-evidence binding | `f49da29c1f439f4470520eec6fd118048bdd2ac15cea2b0a8e5f960cac5f34d4` |

The qualified native module is the unchanged module introduced by Runtime commit
`640f0daccf81c63fab67f50c76d4afd22a8eac39`; the later agent-preview commit preserves
it. The attempt pins its qualification, source files and build record, while the
native result records the object, machine-code and shared-library identities.
Neither the 13-category native suite nor the 17-case host runner suite was rerun.
Private checkpoint bytes and activation snapshots are not included here.
