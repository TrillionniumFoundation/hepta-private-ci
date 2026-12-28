# HCSN material pins and CURRENT snapshot handoff

## Status and scope

The input components have native functional qualification on the exact source
captured for this change: 11 new tests and four original CURRENT-reader
regressions passed on their first attempts (15 selected, no failed, skipped or
retried selected cases). This is component qualification. The earlier PoN Host
qualification and the separately qualified HCSN adapter do not qualify a joint
ordinary product route. The externally frozen combined build remains untouched
and unqualified.

The change supplies two inputs to the existing typed HCSN loader: a durable
record of independently selected public material pins and the exact opened
registry snapshot verified by the existing artifact owner. It adds no ordinary
Agentd/AppServer route, startup configuration, publication permission, Replay
grant, model selection or persistent activation. Default startup is unchanged.

## Owners and required inputs

| Input or lifecycle | Responsible existing owner or caller |
| --- | --- |
| Cell version, store, original operation and duty contract | Trusted host caller, retained from its original authorized material operation |
| Minimum catalog generation and commitment | Caller-held original Cell anchor, independent of a later restoration descriptor |
| Artifact identity, generation, manifest/payload/normalization digests and numeric profile | Caller-selected original material and its real manifest |
| Pin record digest and private pin directory | Host's independent durable configuration/backup custody; the digest cannot be learned from the file being accepted |
| Artifact trust and signed CURRENT floor | Existing artifact authority and independently retained owner state |
| CURRENT publication and writer fence | Existing `LearningArtifactOwnerService` / `LearningArtifactOwnerHost`; this change creates neither |
| Source policy and lineage | Existing Memory/Replay owner, with the actual policy, consumer, workspace and parameter scope |
| Actor lifecycle and resident model | Existing configured shared terminal runtime, same learning sink, readiness and cancellation ownership |
| Clock at use | Existing host/actor clock; a prior snapshot does not freeze time or authorization |

These are real inputs. A test publication, Cell readback, pin-record digest or
newly constructed reader cannot stand in for a production owner, grant or floor.
In particular, the read-only reader is not an `ArtifactOwnerService` and cannot
bootstrap or replace the service required by the existing HCSN actor.

## Immutable material record

On Unix, `HcsnCellMaterialPinRecordV1::prepare(binding)` validates the original
binding and constructs the canonical `hepta.hcsn.cell-material-pins.v1` record.
All content is public identity data. It contains no private key, request body,
writer lease, Replay grant or FinalUse capability. Preparing a record alone
proves neither a successful Cell operation nor authorization to load it.

Before `persist_new`, the caller must durably retain `record.digest()` in its
existing independent configuration/backup custody. This API deliberately does
not create a new authority store for that digest. `persist_new` accepts four
already existing absolute canonical roots. The pin root must be owned by the
effective user with mode `0700`, outside the Cell owner, restored-payload and
artifact-owner roots. Canonical ancestry and equal root identities are rejected.
These checks do not establish independent mounts, storage devices, operators or
backups; their independence remains the host deployment's responsibility.

The fixed filename is `hcsn-cell-material-pins.v1.json`. Creation uses the retained
directory descriptor, exclusive creation, no symlink following and mode `0600`.
The file has one link. The writer holds an exclusive file lock, writes the exact
prepared bytes, syncs the file and parent, and reads back through that same file.
It verifies the original file and directory identities before reporting success.
There is one immutable record per private directory. There is no overwrite,
replacement, append log, generation mutation or automatic alternate directory.

Any failure after the name is created is `PersistenceIndeterminate`. Preserve
the original file and independently retained digest. A subsequent
`read_existing(root, digest)` may acknowledge exactly matching complete bytes by
syncing that existing file and directory. It cannot fill a partial write, erase
an incompatible record or choose a new expected digest. Missing, truncated,
oversized, mismatched, linked or noncanonical records fail closed. A failed
read does not create a file. The original source directories may be lost without
preventing a read of independently retained pins.

The reader checks regular-file metadata and the `1..=4096` byte bound before
allocating the encoded byte buffer, reading or decoding JSON. It rejects an
extra byte, noncanonical/unknown fields, unsupported schema, malformed fixed
width digests and a different independently held record digest. The encoded
record has a 4 KiB limit; this is not an exact process RSS limit. Filesystem
operations are synchronous, and this API makes no hard preemption or power-loss
guarantee beyond successful operating-system sync calls. Nonblocking advisory
locks and private paths do not defend against a privileged actor that controls
both the retained digest and all its backups. Platform filesystem behavior still
requires real qualification.

## Existing CURRENT to exact File

`ArtifactOwnerCurrentReaderV1::open_existing` still requires the existing root,
artifact trust, independent signed floor and trusted current time. The new
`current_registry_snapshot(now)` uses its original discovery, signed-head and
durable-checkpoint checks. It opens the named snapshot once, verifies a clone of
that same open file description with the existing bounded snapshot reader,
rewinds the retained file, rechecks its path identity and rediscovers CURRENT.
Two attempts handle a concurrently advancing head; unresolved changes refuse.

`VerifiedCurrentRegistrySnapshotV1::view()` exposes the verified observation.
`into_parts()` transfers that observation and the original read-only `File`.
It does not reopen a pathname. Replacement of a filename after this handoff
cannot silently substitute the file. Modification of the original inode is
still rejected by the ordinary loader's exact-content check at use.

The same method on `LearningArtifactOwnerHost` retains that host's existing
configured floor semantics; it does not add a floor to a host opened without
one. Returning a snapshot does not transfer the host's writer fence or keep it
alive after owner drop. The separate reader acquires no writer lease or fence.
Neither method promises an authorization lock across later asynchronous work.

## Typed handoff to the existing actor

The following is the intended caller sequence, with all variables supplied by
the actual host owners described above. It is not a new public control route:

```rust
let pins = HcsnCellMaterialPinRecordV1::read_existing(
    pins_root,
    independently_retained_record_digest,
)?;
let observed_current = current_reader.current_registry_snapshot(trusted_now_ms)?;
let (_view, snapshot) = observed_current.into_parts();
let request = restored_hcsn_pen_request_v1(
    pins.binding(),
    RestoredHcsnPenInputV1 {
        observed: actual_restored_material_binding,
        manifest: original_manifest,
        policy_id: original_replay_policy_id,
        snapshot,
        payload: restored_payload_file,
    },
)?;
let result = existing_runtime_handle.call(request).await?;
```

The restoration binding must carry the original minimum catalog anchor, not
replace it with an observed newer catalog. Actual observed catalog state remains
the Cell owner's responsibility. The adapter compares the exact material and
manifest/ABI pins and passes both files to the original loader. The actor still
checks fresh Replay state, CURRENT, manifest registration, withdrawal state and
actual payload bytes. It repeats the relevant checks after asynchronous reads
and at each prediction. A successful snapshot or pin read does not bypass those
checks. A changed CURRENT may require a new snapshot; an old one is no fallback.

The caller must already have the real runtime bootstrap, owner service and source
policy. There is no product configuration or wire representation for those
capabilities in this slice. No returned observation or model handle here is a
durable activation receipt.

## Functional qualification and retained failures

The new snapshot tests exercise original writer-fence ownership, same-file
handoff after pathname replacement, original-inode corruption, an advancing
CURRENT followed by rollback below a retained floor, expired CURRENT and a
missing snapshot. The new pin tests exercise reopening after loss of the three
source namespaces, absent/wrong/partial records without repair, overlapping
roots, pre-read length bounds, malformed/canonical wire constraints, permissions,
hard links, symlinks, a held writer lock and replaced directory identity.

The actual 15 selected cases completed in 68.245 seconds through the repository's
`just test` runner, with its original 60-second per-test bound and one permitted
retry; no case used a retry. The strict JUnit identity set includes six material
pin cases and nine CURRENT-reader cases. The 481 other filtered cases were not
executed and are not part of this result.

The first qualification wrapper exited 1 after the successful test command
because it looked for JUnit under `CARGO_TARGET_DIR`. The original runner actually
wrote `codex-rs/target/nextest/local/junit.xml`. That failure is retained. A separate
600-second read-only postcheck, without repeating any test, verified the actual
JUnit and the original source, lock, guard and two test-binary pins, and exited 0.
Its receipt SHA256 is
`f7aa042a03333665d93ed91cec83fd28b9c9c8895dff7e8d9d096ef0bad554d1`.

Repository formatting, scoped `just fix` and scoped Clippy completed on this
source. The earlier compile/list attempt exhausted its 1,800-second budget, and
its successor encountered LLVM allocation failure under a 4 GiB address-space
limit. Those failures are retained. A new compile-only comparison with an 8 GiB
address-space limit and unchanged 8 GiB task memory cap completed; the actual
functional qualification used the original 4 GiB address-space limit.

The checked source scope comprises 10,832 materialized file contents, 11,287
tracked paths required to remain unmaterialized, the exact added-path list, two
dynamic input directories and current/cached Rust dep-info. It is not a hermetic
proof covering arbitrary undeclared build-script reads. External dependency cache
contents were not rehashed; the original dependency locks were pinned. Source
and binary checks are before/after observations under the same host owner, not
an immutable filesystem snapshot against an arbitrary privileged writer.

No dependency or lockfile change is included, so the repository's dependency
change trigger for Bazel lock regeneration does not apply. No Bazel execution
result is claimed. The existing published Host result, the separately qualified
HCSN adapter and all frozen/failed combined-build evidence remain separate.
Ordinary startup composition, live withdrawal distribution and persistent model
activation remain additional work; this component result does not authorize them.
