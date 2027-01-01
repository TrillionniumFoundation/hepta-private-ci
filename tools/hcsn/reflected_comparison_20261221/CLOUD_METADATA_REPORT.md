# Colab metadata qualification

On December 21, 2026 (America/New_York), the frozen metadata-only source was
submitted once through the installed hepta-runtime compute router. The Colab
task succeeded. Its original 998-byte artifact was retrieved and independently
matched to the adapter's declared SHA-256. This is resource qualification, with
zero model calls and zero training updates.

## Observed environment

| Item | Original observation |
|---|---|
| Provider and requested accelerator | Colab, CPU |
| Machine | x86_64 |
| CPU | Intel Xeon CPU at 2.20 GHz |
| Python | 3.13.18 |
| libc | glibc 2.39 |
| Kernel | 6.6.159+ |
| CPU affinity | Available `[0, 1]`; probe set `[0]` |
| Rust compiler | Not installed in the observed runtime |
| Public pinned GitHub fetch | HTTP 200; 6,769 bytes; expected SHA-256 matched |

The probe used a 60-second router timeout, a 15-second process CPU limit,
1 GiB address-space limit, 256 KiB individual file limit and 64 file descriptors.
Its measured body before artifact writing was 0.264874679 seconds. That narrow
timer excludes allocation, dispatch, collection and cleanup; it is not a
training-time measurement.

The public source is pinned at commit
`65d8112a742dbb04766c14dd44e810d8a53c797c`. The downloaded README is pinned at
`9368807ed34da497b6a59cc4e458156ed3af9716`; both identities appear in the linked
machine-readable records. A later scientific run must verify its own actual
runtime and input identities instead of inheriting this host observation.

## Retrieval and resource lifecycle

The first two collection calls returned `ACCOUNT_OR_REQUEST_BUSY` after their
bounded lock waits. Read-only lock observations preceded the next recovery call.
The third call retrieved and verified the original artifact and both logs, then
its release phase returned `FIXED_RUNTIME_NOT_FOUND`. Reconciliation of the same
original release returned the same error. The subsequent official inspection
reported `REMOTE_TERMINAL`, `compute_succeeded=true`,
`cloud_execution_stopped=true`, and retained verified outputs.

The task was not submitted again. No account lock, launcher, runtime binding,
ownership rule or release registry was manually modified. After the installed
router's minimum-age condition was satisfied, an official inspection of the
same request observed zero account assignments and the original runtime absent.
At 2026-12-22 04:21:34 UTC it retired the reservation as
`RETIRED_REMOTE_ABSENT`, with `remote_mutation_performed=false` and the successful
outputs retained. This closes the outstanding reservation through verified
absence. It does not change the original release call's `unknown` effect into
a confirmed deletion or relabel the lifecycle `COLLECTED`.

## Evidence

- [Original metadata artifact](CLOUD_METADATA.json): 998 bytes,
  SHA-256 `62612fd6e4d43533eb79a0a53dd0342dd44fb85844d1902e16b743eb18b8a33d`.
- [Public execution and collection receipt](CLOUD_METADATA_RECEIPT.json).
- [Final absence reconciliation](CLOUD_METADATA_LIFECYCLE_FINAL.json); the earlier
  receipt remains the historical snapshot before retirement.
- [Frozen metadata source](cloud_metadata_probe.py).

Original operator and router responses, including host/account identifiers, are
retained in the private execution workspace. The subsequent comparison used a
separately frozen scientific protocol and completed its own actual Colab run,
artifact verification and confirmed resource release. Its independent
[execution receipt](CLOUD_EXECUTION_RECEIPT.json) records that lifecycle;
no scientific result is inferred from this metadata probe.
