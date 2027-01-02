# Native worker observation export

The existing native worker accepts an optional
`--capture-native-turn-record ABSOLUTE_NEW_FILE` argument. Capture remains off
when the argument is absent. It records this worker's own completed invocation;
it does not intercept another agent.

The destination must have an existing canonical parent directory owned by the
caller with mode `0700`. The resulting file is private (`0600`). Existing files
and symlinks are refused before inference, and final publication also refuses a
destination created concurrently. The caller must keep its private directory
stable. The device/inode recheck does not provide full directory-descriptor
isolation against a malicious process with the same UID.

Capture cannot be combined with context retrieval or any intelligence-run
argument. Only a fresh, successful, durably settled native observation can be
exported. Reopening a completed journal does not recreate that observation. The
complete serialized record must fit the existing 64 KiB bound; an accepted
prompt or a completed inference can still exceed this export bound.

Standard output retains the original model-result JSON. A successful export adds
only a metadata receipt to standard error, including the path, byte count and
digests. Export errors return a nonzero exit status. In particular, a directory
sync error after publication can leave a complete file without a success receipt.
Do not automatically rerun inference or delete a file of uncertain identity.

This local operator opt-in grants no Memory write, sharing, Replay, training,
adoption or reward authority. A stored file is a record, not a restorable private
`NativeObservedTurnV1` capability. Its provider response is not a correctness
label or proof of a complete tool trajectory. A production Memory importer needs
its own owner authorization and recovery contract.
