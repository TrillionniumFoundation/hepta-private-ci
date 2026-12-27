# Descriptor-relative whole-root sampling: source-only increment

Parent execution package INDEX d2ba7ca595e143605427d93fb938d57a76fbd632, EXECUTION_BUNDLE a50fbc4e5d7e37b19bea516992d9e65e1cd853a6. This payload changes only WorkerDisk.scan in minilm_disk.py. It is not a new complete qualification freeze or a claim of execution.

## Concrete performance defect

The parent performs os.walk, then per-directory Path.resolve and extra is_symlink calls, and then repeats Path.resolve over the full ancestor path for every ordinary file. The original OwnedCommand synchronously calls the full sample before its next stdout/stderr drain. Root reports the failed Cargo attempt spent 1,017,688,880,130 ns in 48 disk-sampling attempts, out of approximately 1,500 seconds. Those actuals are reported by Root; this increment has not independently fetched the raw failure.

The successor opens the root's parent once and descends through held directory descriptors using O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC. os.scandir(fd) supplies entry names; ordinary file metadata is read relative to the held directory descriptor with follow_symlinks=False. It removes the per-ordinary-file ancestor resolution and avoids reclassifying every child directory by a second path-based is_symlink call. No speedup factor is asserted before a bounded same-root comparison.

## Namespace and completeness

Every opened directory is joined to its parent's held descriptor and child name before entry and again at exit using no-follow stat and dev/ino identity. The named root and its canonical parent are rechecked at the end. A descriptor remaining valid after rename is not alone treated as proof of root membership. A vanished name during an active sample is recorded, while an observed replacement or symlink is rejected. A strict sample also requires full nine-field directory metadata before/after equality.

All named files and directories are visited. Repeated directory dev/ino values are recorded but never used to deduplicate or reduce the byte count. All regular hardlink names are charged separately as before. The exact two license-link exceptions remain the original license_link implementation, including content/target checks; the new branch additionally joins the link metadata back to its held directory. The single permitted active feature socket keeps its original path, mode, owner and size rules. Unknown symlinks, sockets or non-regular files are rejected.

For a quiescent tree, ordering is unchanged: a directory's identity, sorted non-directory entries, then sorted child directories. The identity encoding remains json.dumps([relative, list(stamp)], ensure_ascii=True, separators=(',', ':')) plus LF. The original root './' representation is retained. Thus identical observations have the same metadata digest, entry/directory counts and logical st_size sum. This is sampled observation, not an atomic snapshot, writer exclusion, filesystem allocated-block measure or whole-host scan.

## Original gates retained

- Original Owner7 bytes: 18,154 / e4c1b17976b1079e768fc92ebabad290b52dbdbbeb918ee3e5f345f911ccda16. No Owner edit.
- Ten-second full-sample interval measured from completion of the same meter's prior full sample; no sampling frequency reduction.
- At most 200 whole-root sample attempts; at most 2,400 free-space observations; the original one-second free-space cadence.
- At most 100,000 non-directory entries, 30,000 directories, depth 64, relative file path bytes at most 4,096.
- Isolated-root 12 GiB, aggregate 20 GiB, and free-space 12 GiB floors unchanged. No memory or qualification H ceiling change.
- Strict ordinary files still receive initial and final no-follow metadata observations.
- Original license_link, check_free, sample, report and all other source files remain byte-for-byte unchanged in this isolated increment.

The new walk additionally bounds enumeration by 130,000 returned names and 160,000 next attempts, derived from the unchanged file/directory maxima on a stable tree. It holds at most 66 explicit directory descriptors (root parent plus depth 0..64), plus one active scandir iterator. Iterator closure precedes recursion; all explicit descriptors close on normal and exceptional paths. The API counters are not physical I/O counts; DirEntry.is_dir may perform an internal stat on filesystems without a usable d_type.

The first failure and any closure failures remain in the partial root record. No close error produces a completed scan. The ordinary read-only parent descriptor is never enumerated.

## Exact source delta and static scope

Four unified hunks, +189 / -38; forward and reverse line reconstruction are exact. Parent non-scan text and original Owner bytes have been compared in memory. Python compile, scan comparison, Cargo, model execution and H have not run.

A forthcoming bounded comparison must run one strict parent scan and one strict successor scan of the same closed root, with no output written inside that root. It must compare counts, bytes, sorted metadata digest and license identities, preserve errors, and report timing without a mandatory speedup threshold. That comparator is separate work; it is not included or represented as executed here.

## Warm continuation boundary

Keep the old build_run_v2/target at its original absolute path. A successor must use a new source_v4, build_run_v3 and AUTH_build_v3, preserve the old seven immutable output originals, and explicitly treat only the old target as mutable reuse. The old target was already excluded from the immutable output manifest.

Full-content admission of that target is a separate, bounded, post-Owner-closure observation with its own accounting. It cannot be inferred from the incomplete in-flight disk sample. Main execution must rejoin its accepted target manifest to fresh complete metadata before the next Cargo call. Full-content admission and final output preservation must not be hidden inside the unchanged qualification I/O budget.

The next Cargo is actual Cargo attempt 2 and qualification-stage attempt 3; earlier stage 1 failed before any Owner. The original eight pure Rust cases, four ORT forwards and one real Cell case remain unexecuted first occurrences. Source/authority/target-admission actual slots remain null until independently accepted by Root.
