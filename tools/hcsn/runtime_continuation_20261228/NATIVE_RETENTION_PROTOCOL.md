# Real native return-retention qualification, 2026-12-28

## Frozen question

The main-branch return-retention repair at source SHA256
`48a55c78400ecb5a5d83e7310f5a9e78585f5355e11c79baec588560320e5bbf`
was tested with 18 Python fixture calls and static checks. Its handoff explicitly
leaves real native/full numerical qualification and per-call fsync cost open.
This run checks that exact repaired runtime with the original native ELF and the
unchanged original numerical workload. It is not a new method search or speedup
claim. No old source or result is replaced.

## Resource and execution contract, declared before the run

Cloud T4 readiness was queried through the installed HeptaCompute router on
2026-12-28. All three Colab accounts returned `AUTH_KEYRING_LOCKED`; all three
Kaggle accounts returned `HTTP_ERROR`. No cloud runtime was allocated. The native
qualification therefore uses an explicitly identified existing Linux x86-64 CPU
environment with an existing Torch installation; it does not require a GPU.

The selected host is `pocket4`, observed Linux x86-64, Python 3.14.4,
Torch `2.13.0+rocm7.14.0`. The resolved interpreter SHA256 is
`52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41`.
Only CPU tensors are used. The native run hides CUDA/HIP devices, limits its
own transient job to 200% CPU and 4 GiB memory, and uses nice adjustment 10.
These are per-task restrictions, not changes to machine or account policy.

Exactly one full native qualification is authorized under a 600-second wall
budget. There is no automatic retry, parameter search, tolerance change or
fallback numerical implementation. The source package, interpreter, host,
original process stdout/stderr, exit status and complete artifact bytes are
retained. A timeout or unknown process outcome remains unresolved or failed.
The scientific run uses a fresh directory and rejects an existing destination.

The original qualification remains 12 trajectories of 512 solved steps, four
32-step frozen service trajectories, 12 invalid input rejections before FFI,
and 77 pinned Torch coefficient/sequence points for each of Float64 and
Float32. Thus a successful full run executes 6,426 two-state transitions,
12,852 native scalar invocations and 25,706 journal records. Original Q24
coefficient flooring, native guards, RK4 checks and error tolerances are kept.
The maximum journal capacity remains 26,000 records and 64 MiB.

## Acceptance and separate readback

Success requires the actual outer process to finish successfully with complete
durable stdout/stderr, no `FAILURE.json`, the expected source/input identities,
the original qualification's explicit gates, and a closed unpoisoned journal.
A `passed` field or `scientific_checks_completed` terminal alone is insufficient.

A separate saved-byte verifier never invokes a native function or model. It
checks the complete journal hash chain, canonical bytes, record and call
ordering, header source/ELF/profile identity, exact integer affine equations,
request/return pairs, old-state linkage, all trajectory-to-journal state values,
frozen service input cases, complete counts, acknowledged-prefix fields and
the source/input hashes after execution. It computes summary error maxima from
the saved original trajectories without rerunning the numerical equations.

The verifier records full original artifact SHA256 values. Public projections
may replace private file paths, but they have distinct identities and never
claim to be original receipt bytes. Full native journal values are unchanged.

## Interpretation limits

The observed wall/CPU duration includes native calls, Python, 128-stage RK4 per
step, journal writes/fsync/readback, Torch setup and the unchanged scientific
checks. One observation cannot establish throughput, durability under hardware
failure, universal native refinement, all-platform support or a GPU speedup.
Only the two-state Q24 affine transition is native. Channels, exponentials,
matrix projections and whole-network work remain external. No global HIA slot,
credential configuration or another user's process is modified.
