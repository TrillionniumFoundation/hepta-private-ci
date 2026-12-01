# PTQ weight-only execution envelope — DRAFT

This is one proposed public-input arithmetic run. It consumes the already reviewed
scientific source at fc8a622d63f010d9a93d0d7c3d66c515b9f1bc45 without changing its
eight operational files or its four fixed quantized endpoints. No arrays, quantizer,
exact residual audit, CIFAR examples, neural network or provider request has been
executed by this preparation.

## Route and identity

The proposed route is one private Kaggle CPU script, Internet disabled, with no
Dataset/model/kernel mounts. All three original public files travel as opaque
inline bytes in a separately authenticated input ZIP. The source and input ZIPs
have separate whole SHA-256 and member manifests. The formal script limit is
2 MiB. This CPU-only NumPy arithmetic is not a CUDA workload.

Request identity: `wsp-public-ptq-weight-only-4cbd-v1`. The source/input root is
`/tmp/hepta_public_ptq_weight_only_v1`; bounded evidence alone is exported under
`/kaggle/working/ptq_weight_only_v1`. Existing directories or claims reject.
The assembler requires an explicit private existing-account binding, never a
public default account alias. The safe entry projection is not byte-identical
to the complete private execution protocol.

The unchanged original account guard and its literal virtualenv invocation are
required. The three adapter modules remain the known original bytes. The new
account wrapper changes only identity, payload/manifest/limit binding and removes
the unrelated Dataset dependency. It provides submit-once and read-only
status/log/artifact operations on that same request.

## Ordinary process ownership and budgets

| Layer | CPU | Wall | Address space | File size |
| --- | --- | --- | --- | --- |
| Scientific body | 90 s soft / 95 s hard | cooperative 120 s | 2 GiB | 64 MiB |
| Science supervisor | same child limits | 125 s plus 3 s cleanup | 2 GiB child | 64 MiB child |
| Complete owner process | 100 s soft / 105 s hard | external deadline: 145 s minus elapsed loader time, plus 3 s cleanup | 2 GiB | 64 MiB |
| Loader + owner + science + export acceptance | 100 CPU s total | 150 s from loader entry | 2 GiB | 72 MiB |
| Provider request | session timeout 300 s requested | server hard enforcement unknown | provider managed | output cap 72 MiB |

These are ceilings, not predicted running times. Scientific source still requires
48 MiB journal space plus its 16 MiB reserve and 192 MiB free-space admission.
There is no automatic increase, retry, alternate method or replacement identity.

`supervisor64.py` differs from original 11037-byte
9bc0f7b69d57c948f9a05f4b87b1303016ec5897c9cfee61a377b69b664ba214
by exactly the child `RLIMIT_FSIZE` line, from 32 to 64 MiB.
This is a new, explicit PTQ profile. Only `supervise` and `write` are called.
The legacy `main` and `inventory` still contain their old contracts and are
never invoked; no old 32 MiB execution qualification is claimed for this profile.

The outer observer waits for the complete owner, including its waited science.
Its wait4 CPU must not be added to the nested science CPU again. The loader adds
its cumulative process CPU, including pre-entry process work, once. The body and
owner's final writes/exits are covered by the enclosing wait4. The final loader
receipt/manifest writes, loader exit and provider tail are explicitly unmeasured.
Whole-wall timing starts at loader entry, not at provider allocation.

## Retention and failure semantics

The owner authenticates all eight science files, all three owner files, both
protocols, the unique request and all three input files before science dispatch.
It durably records a create-only dispatch claim. A claim or UNKNOWN result is not
permission to replay.

Known cleanup permits bounded reads of the original journal/result and closed
streams. The owner makes a ZIP, then independently reopens every member and
checks membership, CRC, size and whole SHA. Unknown cleanup permits no science,
stream or archive traversal. Returned external process evidence is placed in
memory before any subsequent receipt/export operation, preserving evidence if
that later step fails. A known-closed incomplete science journal is exported
as a failure prefix if no complete archive exists.

The loader distinguishes FAILED_PREPARATION (no owner dispatch attempted),
FAILED with a known-closed writer, and UNKNOWN after an attempted dispatch whose
closure is unproven. It never interprets a preparation refusal as a completed
scientific method. Even COMPLETE means only the declared bounded arithmetic
and protection gates, not accuracy, generalization, optimal rounding or NDU.

## Preparation and freeze

`assemble.py` reads only bytes, JSON and ZIP structure; it parses Python ASTs
without importing any scientific module or NumPy. It authenticates all sources
and three opaque input files, creates source/input ZIPs with deterministic
metadata, reopens all members, and substitutes exactly three literal values into
the loader template. It does not change a DRAFT protocol to FROZEN.

The science and ordinary-owner statuses must both be DRAFT or both already
FROZEN. A DRAFT capsule is deliberately non-executable. The private account
entry is frozen only when both consumed profiles are already frozen by the
reviewed metadata step. No production account, installed source or original
OAuth configuration is changed.

Current missing gate: root's complete wrapper/request review and final immutable
source/whole-capsule confirmation. Runtime remains the sole H operator for the
subsequent separately authorized source-stage and one business request. No new
owner/control suite has been introduced; actual ordinary wait4/cleanup and
whole original-byte readback will be evidence of this particular execution.

## Separate future workloads

The fixed five-arm CIFAR test replay and restricted original 4-bit AdaRound
calibration remain separate DRAFT designs. Their data delivery, source and
compute budgets are not authorized by this weight-only envelope. The former is
author NumPy CPU inference; allocating a GPU does not convert it to CUDA. The
latter uses gradients and additional calibration data and therefore has a
different information and compute budget.
