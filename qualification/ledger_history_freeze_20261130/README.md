# Bounded historical dataset freeze through the current owner

This component was implemented and tested on exact Hepta source
`d28e19fb275915ec6336ca8c0e2a4d87ad871975`. These are ledger-package
observations, not a claim that a later stacked branch or the Agentd contextual
consumer was executed with this change.

## Behavior

`LedgerWriter::freeze_dataset_at_anchor` accepts an existing freeze plan,
`LedgerAnchor`, the original signed evaluator evidence, explicit replay bounds
and the caller's current time. It derives history exclusively from the current
writer's owned, verified records. It accepts no caller records, snapshot, source
set, cuts or producer principal.

The current backend and independent witness must agree without lag, including
segment and seal state. The requested sequence must be nonzero and present;
the record at that exact sequence must have the requested sequence and chain
digest. Both prefix-record and canonical-frame-byte limits are checked before
any history copy. The bounds cannot exceed 4,096 records or 8 MiB; callers may
choose lower limits. Every prefix record counts, including records excluded
from the eventual dataset. No full current-history snapshot is allocated.

The original signing-payload and freeze helpers replay this bounded prefix and
compare every complete generated record with the owner record. The original
signature is then checked through the current evaluator verifier and current
time. The plan must use the current objective. The resulting receipt is checked
against the current active projection, so later correction, source unlearning
or inherited revocation still refuses the old dataset. A changed trust digest,
revoked or unauthorized evaluator, expired evidence or invalid signature also
refuses it. Historical credential metadata is never treated as a signature or
substituted for current time.

The method holds one immutable owner borrow throughout and neither writes nor
repairs ledger, witness or trust. It does not retain an authorization cache.
An unrelated later append can preserve a valid historical freeze; it cannot
resurrect an inactive source. The original current-head `freeze_dataset`, its
signature domain, public error enum and full-current-history inspection APIs
remain unchanged. A consumer must opt into this method through its separately
versioned historical profile; existing contextual V1 remains current-head-only.

## Actual validation

The original command was run with Rust 1.96.0, the original workspace and
lockfile, unchanged Cargo profiles, one compilation job and no nextest retries:

```bash
just test --locked --offline -p codex-hepta-learning-ledger --retries 0
just fix --locked --offline -p codex-hepta-learning-ledger
just fmt
just fmt --check
```

The package executed **131 tests successfully**, including seven new owner
methods. The original ignored target-host growth curve remained ignored:
`production::tests::growth::signed_product_history_curve_append_lookup_reopen_and_exact_retry`.
Its original reason is retained in the test manifest. This is not a zero-skip
claim and does not cover optional feature suites absent from this command.

The first package run passed. Independent review requested a stronger budget
counterexample, which was added to the existing budget method: two selected
sources and an unrelated retrieval record create a three-record prefix. A
two-record limit or a byte limit covering only selected sources refuses it;
the complete three-record and exact full-frame byte limits accept it. The
necessary second package run also passed, with the same 131 executed methods.

The controls cover complete receipt equality at the current head, unrelated
append and actual reopen, exact sequence/hash selectors, record/byte boundary
refusals, genuine evaluator signatures, plan mutations, current time and trust,
evaluator role removal and revocation, actual corrected outcomes and authorized
unlearning, and recovery of a prefix spanning two real segments. The Linux
I/O fault control uses actual read-only handles, following the original durable
ledger test profile: poisoned owners refuse reads; a real ledger commit with a
failed witness write remains refused after recovery until the original exact
owner retry reconciles it. That added I/O fault method is Linux-specific; the
other six methods are portable owner tests.

Two `just fix` attempts ended with a child signal 9 and no Rust source error.
Their logs and unchanged-source receipts remain in the archive. After the
separate Agentd build cache was moved out of shared memory, the same command,
source and profile passed. No kernel OOM diagnosis is claimed. Original
dependency warnings remain in the logs. The successful lint made no source
changes; repository formatting was then applied. Per `AGENTS.md`, tests were
not rerun after lint/format. Tested source bytes, final source bytes and the
formatting comparison are retained separately.

## Cost and remaining scope

The byte limit counts canonical input frames. It does not bound total RSS or
claim a measured CPU advantage. Budget preflight may encode one additional
already-bounded frame before refusal. The two original helpers each perform a
complete prefix replay; indexes, copies, validation and signature work must be
counted. Original root-outcome validation can accumulate quadratic scans, so
these replays are not described as linear-time work. Current source activity
uses the replay-built digest index and does not replay the later suffix.

This change adds no key, issuer, signing domain, receipt authority, model
selection, lineage handoff, settlement, reward or runtime activation. It does
not authorize artifact use by itself. Current resource, withdrawal and FinalUse
guards still apply. A dataset beyond the explicit prefix limits is refused;
checkpointing or a private bounded projection cache is separate work.

`observations.tar.xz` retains raw command logs and receipts, the exact named test
manifest and ignored-control declaration, tested/final source snapshots and
compatibility checks. `MANIFEST.json` pins the archive and final source files.

## Restoring the original evidence file

The complete `observations.tar.xz` is retained byte for byte in Git commit
`026777d3aad11328f6f952fdfa2b46a72806befa`. The current checkout stores
`retained_file.json`, which pins its original path, mode, Git blob, byte length
and SHA-256. Original README bytes remain the prefix above this addendum;
historical metadata and its original success and failure observations are
unchanged. Historical README hashes refer to that original prefix.

From the repository root, restore the original path with:

```sh
python3 scripts/restore_retained_file.py \
  --pin qualification/ledger_history_freeze_20261130/retained_file.json \
  --output qualification/ledger_history_freeze_20261130/observations.tar.xz
```

This command reads only local inputs and validates the complete file before
creating the output exclusively. It does not extract or execute the archive.
For a shallow checkout or source ZIP without the pinned objects, append either
`--source-repository /path/to/complete/local/repository` or
`--artifact-file /path/to/the/original/observations.tar.xz` to the command. Missing
objects cause an explicit refusal; no network fetch is attempted. Existing
corrupt local files are refused instead of falling back to another source, and
an existing output is never overwritten. A restored historical archive does
not establish qualification for a later source revision.
