# Original-reader platform contract and ACK regression correction

Review date: 2026-12-27. Implementation base:
`5f9dc06476ef3e1ea5478700f2aff0be1024f955`.

## Established source contract

The independent `LearningArtifactReadViewV1` is a Linux-only public profile in
the existing product. This boundary predates the consolidation and the new ACK
regression. It is not evidence that macOS could never implement such a reader.

The introduction commit
`713e81b5620827bd8a0e2bd64220e99f6c241a72` added all four of these Linux gates
together:

| Source | Introduced behavior |
| --- | --- |
| `codex-rs/hepta-learning-artifacts/src/owner_host.rs` | `owner_original_reader.rs` is registered only for `target_os = "linux"`. |
| The same file | Its `LearningArtifactReadViewV1` re-export has the same Linux gate. |
| `codex-rs/hepta-learning-artifacts/src/lib.rs` | The public crate re-export is Linux-only. |
| `codex-rs/hepta-learning-artifacts/src/owner_service_tests.rs` | The original `owner_read_view_tests.rs` suite is Linux-only. |

Those product gates are also present in the #8803 donor
`a9d6327fa7f6d7a60a984bd3563ee92de5088e7f`, in the parent of ACK-fix commit
`aad0b0e7c208b3562b7145b5f6bd71e4059a62b9`, and in this change's base.
The `aad0b0e` patch newly registered
`original_read_view_keeps_failed_ack_phase_chain_fenced_after_restoration`
for both Linux and macOS even though its required public reader is not
exported on macOS. This was an incorrect test platform annotation introduced
by the consolidation work.

## What the underlying code actually does

`owner_original_reader.rs` uses Unix metadata (`dev`, `ino`, `uid`, `mode`),
ordinary filesystem reads, a mutex, bounded checkpoint recovery and a retained
signed-head floor. `DirectoryPin` records metadata and re-observes it; it does
not itself retain a directory descriptor. `owner_selection_files.rs` returns
validated paths and explicitly leaves actual descriptor retention and loader
checks to its caller. No Linux-specific syscall or Linux flag constant was
found in these two direct implementation files.

The original reader also uses `owner_service::DurableWithdrawalFloor`, whose
re-export is Linux-only. That floor's actual implementation supports Unix
filesystem operations and explicitly rejects its complete-floor read on
non-Unix. These facts establish a broader platform exposure/qualification
boundary, not a basis for inventing a missing macOS implementation or widening
several product gates merely to compile one new test. No such gate is changed.

There is a separate existing macOS-capable reader:
`ArtifactOwnerCurrentReaderV1::open` in `owner_observed_reader.rs`. Its original
observation profile is explicitly compiled for Linux and macOS, and its
`owner_observation::open_regular_existing` helper already selects the actual
Linux and macOS `O_NOFOLLOW | O_NONBLOCK` constants separately. It retains the
observation file and validates current named/held identity. This is the
appropriate product API for an added macOS read-only ACK regression.

## Smallest coherent test correction

Only test source and this review change:

- The new sticky independent-reader regression is now Linux-only, matching the
  original product and original test-suite gates. Its complete function body
  and every assertion are unchanged, including the failure that remains
  fenced after the original Prepared file is restored.
- The six existing unconditionally registered ACK regressions remain enabled
  on macOS. They retain full phase-chain/startup-scan checks, missing-ACK refusal
  plus explicit writer continuation, exact bytes, complete provenance, changed
  original intent, and sync-failure retry behavior.
- A new Linux/macOS `observed_reader_requires_the_complete_ack_chain_without_repair`
  test uses the real supported observed-reader API. For both ordinary and
  complete-provenance stores it individually moves each of the five original
  phases, including ACK, outside the transaction namespace. Missing earlier
  phases must produce `CheckpointGap`; a missing terminal ACK must produce
  `CurrentObservationUnsettled`. The reader must not recreate the missing name
  or alter any remaining checkpoint bytes. Restoring the original inode and
  bytes allows this observation profile to reread the same complete registry,
  again without modifying the files.

The observed-reader profile and the independent sticky reader have different
failure-lifetime contracts. The new macOS coverage does not claim to give the
former the latter's sticky-fence semantics or expand product capabilities.

## Validation

Direct comparison confirms that the existing sticky-reader function body and
all other existing ACK test functions remain unchanged. Product source,
platform gates and platform-specific filesystem constants are untouched.
`git diff --check` passes.

Cloud `just test -p codex-hepta-learning-artifacts`, scoped `just fix`, and
`just fmt` cannot execute because the commands/Rust toolchain are absent; no
native macOS or Linux test pass is claimed here. The new observed-reader case
needs native Linux and macOS execution. Its supported macOS path is established
from the existing implementation and separate constants, not a new capability
assertion made by this test change.

Evidence was taken from the fixed introduction/donor/pre-ACK/current commits
listed above. An additional broad `git log -G` walk could not complete because
one older promisor object was unavailable with lazy fetching disabled. That
unneeded history walk is not treated as proof about every historical ref.
