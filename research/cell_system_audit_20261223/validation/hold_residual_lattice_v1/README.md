# HOLD residual-budget and lattice evidence handoff

This bundle preserves the raw artifacts of two fixed scientific qualifications, all scientific failures in their route/version history, source identity, reviews, and post-run read-only checks. It is a private evidence bundle; public research summaries omit machine paths and account details.

## Actual environments and counts

| Study/run | Actual environment | Scientific outcome | Actual native calls |
|---|---|---|---:|
| HOLD residual V1 | ROG local CPU through HeptaRuntime | PASS, 20 fixed rows | 0 |
| Lattice transport V1 / source V1 | Plan only; payload limit rejected | No allocation or scientific execution | 0 |
| Lattice transport V2 / source V1 | Colab through HeptaRuntime | FAILED at host fixture logging after completed main cases | 309 |
| Lattice transport V3 / source V2 | ROG local CPU through HeptaRuntime | PASS, 20 episodes, 40 policies, 49 rejections, 32 phases | 324 |

The two lattice scientific runs total 633 known native calls. Source V2 changes only two `kind=` logging keywords to `fixture_kind=`. All helper, case and protocol bytes remain fixed. The failed Colab run was collected and released. Subsequent cloud readiness checks found no available Colab/Kaggle slot, so the parent explicitly authorized the ROG local executions. The immutable artifact names `CLOUD_*` do not change the actual environment.

## Original complete archives

- `hold-residual-validation/retained/ROG_V1/CLOUD_OUTPUTS.tar.gz`: 126,001 bytes; SHA-256 `56a121263fdb10d50ac584d8646a1d0b4b49bcac015c76d99c459bbef07358f6`.
- `lattice-edit-validation/retained/FAILED_V2/CLOUD_OUTPUTS.tar.gz`: 668,143 bytes; SHA-256 `6d487ea92313f54462d93cf6b71bc671d00ad573df28abb9869420247ec61cc2`.
- `lattice-edit-validation/retained/ROG_V3/CLOUD_OUTPUTS.tar.gz`: 693,391 bytes; SHA-256 `95be9f9de83a620e040645cbd1e9ca852cdba11dde726762443b4adfd226b587`.

These three archives are included unchanged. Each has its original member manifest and execution record. Expanded copies and transport chunks are omitted from this outer bundle to avoid storing the same raw files repeatedly. Extract an original archive into the adjacent `raw/` directory if examining members or using the supplied read-only checkers. The scientific source packages and actual frozen wrappers are also retained with their version identities.

## Route and resource receipts

- `hold-residual-validation/COMPUTE_AND_LOCAL_RECEIPTS_V1.json` includes the failed cloud plan, readiness observations and the authoritative local terminal result.
- `lattice-edit-validation/COMPUTE_PLAN_SOURCE_LIMIT_V1.json` retains the first source-size plan rejection.
- `lattice-edit-validation/COMPUTE_RECEIPTS_V2.json` retains original Colab plan/execute/collect/release evidence.
- `lattice-edit-validation/LOCAL_FALLBACK_RECEIPTS_V3.json` preserves the later route observations, local execution, first status-read timeout and subsequent authoritative success confirmation. This confirmation was not a new scientific run.

## Result files and verification

Repository result files are included under their original `cell-latest/research/cell_system_audit_20261223/` paths. They were added after the runs; the seven HOLD scientific inputs and four lattice scientific inputs were checked against the frozen manifests and remained unchanged.

HOLD's retained-data check passed 281 checks over 50 original members, 14 inputs, 16 independently saved generic results, 58 records and 20 terminal cases. Lattice's retained-data check passed 4,071 checks over 82 members, 27 inputs, 324 original frames and 2,592 output integers. Its 309 main frames and all 40 policy values equal the prior failed Colab artifacts after timing fields are removed. Native-limit rejection cases account for the additional 15 calls.

No scientific module import, new planner evaluation, new f0 call, new experiment, parameter search or training occurred during this post-run verification. The read-only checker development history, including a captured schema-assumption failure and the original source, is retained separately from the scientific-run results.

`PRIVATE_EVIDENCE_MANIFEST_V1.json` lists every outer-bundle input's path, bytes and SHA-256. The delivery receipt records the outer archive identity. Publication is handled by the parent agent; this handoff does not push GitHub or allocate any runtime.
