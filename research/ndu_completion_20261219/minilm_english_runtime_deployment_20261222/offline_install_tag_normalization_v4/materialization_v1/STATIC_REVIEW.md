# Author static review: MiniLM offline-install v4 materializer

Status: source-only. No H, host call, candidate compile/import/exec, installer, model or normal-ref mutation was performed by this agent.

## Result

The materializer is a narrow successor of the exact successful-lineage source selected by Root. Its single-file patch has 8 hunks, +88/-54; forward and reverse reconstruction reproduce the full parent/new bytes. Eighteen I/O, JSON, first-error and close helper blocks remain byte-identical to the parent.

The frozen scientific/deployment source is unchanged: 20 files / 195929 bytes from 6517df39b3cd36e9633bbcb901957e8f0990d7e4. The materializer writes those files, the original 14490-byte approved AUTH, and one new receipt. It does not install or create install_v4/venv_v1.

## Specific changes and checks

- Fixed paths change only to source_v4, transport_v4/AUTH.install.json and a unique v4 receipt. Existing acquisition/model/wheel directories are now retained instead of being incorrectly required absent. install_v4 and venv_v1 remain absent gates.
- SOURCE_COMMIT uses the exact normal v4 publication. All source bytes are embedded and individually hashed; the pinned freeze supplies the exact 19-file inventory excluding itself.
- The approved AUTH is compared against the unchanged original template with exact top-level and binding key sets. Only approved and two original Root_review slots can differ. The previous 9278-byte approved AUTH is an embedded, fully pinned input; all 11 inherited fields and both complete prior-acquisition bindings must remain equal.
- The seven fixed Python source names are checked. Each builtin compile is after all content/authority gates and before opening or creating the root hierarchy. Each code object is deleted immediately. No candidate is executed/imported and no .pyc is written.
- All original O_EXCL/O_NOFOLLOW, mode, uid, nlink, full SHA, stable path/fd metadata, fsync, readback, descriptor-close and prefix recording rules remain. Twenty-one payload files are read in full twice. The receipt is independently read back once.
- First error remains sticky. Close-only failure is recorded. Final summary acceptance depends on receipt completion, final inventory and all late close attempts, not just the earlier receipt.complete flag.
- CONFIG.json and REQUEST.json are complete and use the exact already-published approvals. Their H/receipt/install/numeric outcomes remain unknown. The unapproved configuration template is retained only as an immutable field-contract reference.

## Budget

All original caps are unchanged: H60 seconds, work/final monotonic check deadlines 30/50 seconds, 256 MiB, CPU100; 1 MiB requested reads, 512 KiB writes, 128 opens, 4096 read/write calls, 1024 metadata calls, 512 scanned entries and 128 fsync calls.

For the delivered 254713-byte CONFIG and 210419-byte payload, the filled-read parameter bound including a maximum 64 KiB receipt is 741131 bytes; writes at most 275955 bytes. Across the generic allowed 384 KiB configuration / 64 KiB AUTH, the corresponding bounds are 981726 and 327001 bytes. These are full-read bounds; short reads consume additional requested-byte charges and can fail the unchanged cap.

At at most 61 old root entries, the ordinary successful path has 72 explicit os.open calls, at most 8 explicitly owned descriptors, 27 fsync calls, 366 metadata calls and 209 scanned entries. At most one scandir iterator is live; it is never concurrent with a member read/write, so these owned descriptors still peak at 8. These counters are not a census of interpreter startup I/O or every process descriptor. The receipt size gate is independent and can refuse an unusually large metadata/error record. Individual blocking operations and builtin compile are not made preemptible by the monotonic checks; the H envelope remains the external deadline.

## Verification limits and acceptance

95 pure-JS source/structure/hash/diff checks passed. These are construction checks, not Python syntax execution or materialization qualification. The new source itself has not been run. Root must review and dispatch the one request.

Top-level old root entries are observed; old subtree contents and global writer absence are not proved. A failure may leave the new partial prefix. The materializer neither removes it nor retries it.

Accept the actual operation only with the original H's exit0/complete/durable/terminal and both EOFs, the final summary's complete=true with no first/receipt/cleanup errors and final_inventory_complete=true, and the receipt's full identity plus 21 complete payload records, 21 equal readbacks and seven completed syntax checks. The final written prefix includes the 22nd receipt file. This does not certify installation or numerical behavior.
