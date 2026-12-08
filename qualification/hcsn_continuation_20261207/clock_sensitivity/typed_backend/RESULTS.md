# Typed capsule backend: executable result, not source authority

The first frozen backend (`ef958895facb6d2c443e9509d057bd8c02116134`) completed
the preregistered save→new-process restore/advance→third-process restore/read
sequence. Original ROG job `1a2544bdcb6-e37d-1ac1b` exited 0 in
2.903808446979383 s; its inner check recorded 2.825313676992664 s. These overlap.

The backend restored all eight already exposed HCSN/ordinary-linear contexts
from the original coordinate capsule. All **264 complete checkpoint arrays**
and **48 typed readout arrays** were preserved byte for byte across cold read.
The new readout is a directly consumable non-pickle NPZ artifact with every
array's shape, dtype and raw-byte SHA. It contains FP64 features, predictions,
memory, fixed-head eligibility credit and integer ticks; it is not a digest-only
output or a Q24 proxy. The earlier twelve-context cold capsule still has 408
arrays; this eight-context mechanism fixture does not claim to have run all
twelve backends through the new coordinate adapter.

| Case | New state steps | New kernel attempts / calls | Observed outcome |
| --- | ---: | ---: | --- |
| Seal original state at t=1 | 0 | 0 / 0 | Full state equal to original |
| Cold advance to t=1.025 | 12 | 36 / 36 | State actually changed |
| Cold read at t=1.025 | 0 | 0 / 0 | Complete state and readout byte-identical |
| Reissue completed request | 0 | 0 / 0 | Original result and PID returned |
| Pending request without terminal result | 0 | 0 / 0 | UNKNOWN / READBACK_ONLY |
| Split anchor on merged state, both t=1.4 | 0 | 0 / 0 | `qualification_identity_changed:coordinates` |
| Nonaligned target time | 0 | 0 / 0 | `unaligned_physical_clock` |
| Changed typed source component | 0 | 0 / 0 | `typed_checkpoint_identity_changed` |
| Changed request at completed operation | 0 | 0 / 0 | `operation_conflict`, process exit 1 |

The completed-request readback includes the original 12-step cost record. That
record is retained but is not counted as twelve new steps a second time. Each
actual process's wall time is retained independently. Total new numerical work
is **12 steps, 36 kernel attempts/completions, zero fits, zero new scientific N**.
Restore, advancement, read, save and kernel timings and exact artifact byte sizes
are recorded. This phase did not measure peak resident memory, so it does not
substitute an allocation limit or a zero for that missing measurement.

All outcomes are **UNANCHORED / DENY_ALL**. The original anchor and source hashes
establish integrity relative to their supplied references. They do not establish
that the caller's reference is an authoritative current source, approve a model,
or authorize an external effect. Existing HCSN research/HOLD, failed fresh utility
gates and the original five observed plus one UNKNOWN qualification are unchanged.

## Separate lifecycle repair

Review identified that the backend object could previously accept a second
restore, append another copy of its engines and overwrite same-named output
keys. The worker's one-request-per-process route had not exercised that misuse.
The next source epoch consumes the instance on its first restore attempt,
including a failed attempt; all later restores reject before any file access or
state construction. This is enforced independently of worker invocation policy.

The separate original job `1a2545387d9-e37d-1ac86` exited 0 in
0.4627091010042932 s. It verified both a successful first restore followed by a
second restore and a failed first restore followed by a second restore. Both
rejected as `restore_already_attempted`; the successful object's eight engines
and every original state byte remained unchanged. This check executed **zero
steps and zero kernel attempts**, and its SOURCE/EXECUTION/stdout remain in
`evidence_v1/lifecycle/`. It is not a rerun of the previous migration experiment.

## Recovered raw artifacts and remaining seam

The complete first-run archive is available on ROG at
`/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2/typed_backend_v1_complete.tar.gz`,
1,974,245 bytes, SHA256
`b5acaf6621a390290f37a047fb0876fa54926e08613a3dcaa92278fc0a9a40cf`.
All 76 members were recovered locally with version-pinned chunk reads and full
SHA verification; all input/output capsule manifests were then verified.
`evidence_v1/continuation/` retains source pins, launcher receipt, all nine
process results and the deduplicated cost records. Original sources and full
arrays remain in the complete archive.

`NATIVE_FENCE.md` records the independently tested V1 fence extraction. A new
typed checkpoint/request/proposal interface and a native process crossing are
the next implementation stage. Neither this executable backend nor the fence
extraction proves that agentd currently owns or consumes these capsules. Source
authority, deployed owner publication, task utility and recursive improvement
remain distinct requirements.
