# Restore the original hcsn_continuation_20261207 directory

This delivery preserves original stored checkpoint inputs before the original
readers are used. Stored arrays, immutable results, compressed inventories and
failures remain retained inputs. No replacement scientific result is generated.

## Exact original membership

The pin covers all 250 original stored files totaling
19,964,268 bytes from reachable original commit
efba60cdf5e2fb1ed41c0597e023381f349b017a. Every path, file mode, Git blob, length and SHA-256
is fixed. No original member is excluded. The checkout already lacked
3 original files; their exact bytes remain in this same pin
and history. This change retires 6 currently present stored
paths. Other current original source and metadata remain byte-for-byte unchanged.

This guide and retained_tree.json are supplemental delivery metadata. They are
not copied into the restored original directory and do not change its census.
Do not use the partial checkout as the complete historical input root.

## Restore the complete stored directory first

Choose a new private destination from the repository root:

    mkdir -p /absolute/private/history-root/qualification
    python3 scripts/restore_retained_tree.py \
      --pin qualification/hcsn_continuation_20261207/retained_tree.json \
      --output /absolute/private/history-root/qualification/hcsn_continuation_20261207

All input identities are checked before creating the destination. The helper
does not decompress or execute historical payloads. Resolve original reader
relative paths from the reconstructed original directory. Preserve any separate
repository layout and external owner inputs required by its unchanged protocol.

Complete local Git must contain the pinned commit, tree and blobs. A shallow
checkout must explicitly pass --source-repository with a complete local
repository. A source ZIP or host without Git must explicitly pass --stored-root
with original files under their complete repository-relative paths. A current
source ZIP alone cannot supply retired or previously missing bytes. No implicit
fetch or network download is attempted.

Existing corrupt bytes, symlinks, nonregular files and identity mismatches are
rejected. Bad existing bytes never fall back to another source. Existing
destinations are never overwritten. A later output I/O error may leave a newly
created partial destination; that is not a completed restoration.

## Original reader and evidence boundaries

The six audit_coverage gzip files are frozen tree, entrypoint and source-reference ledgers described by the unchanged audit README and MANIFEST.json. Compressed identities and declared logical identities remain distinct. The full original directory also retains three files already absent from the checkout. The audit's manual-review limits, absent upstream producer paths, historical failures and external execution gaps remain visible. The storage restorer does not decompress these ledgers or establish scientific or production-integration claims.

This delivery establishes stored-byte recovery only. It does not execute the
scientific programs, change assertions or budgets, authenticate missing external
inputs, turn a recorded failure into success, or activate a production model.
Historical SOURCE_RETENTION and composition records keep their original bytes
and continue to describe their original source snapshots.
