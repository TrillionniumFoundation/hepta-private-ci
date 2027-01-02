# Historical Core cache continuation

Source commit: c3ea43bcbe275f4674ab7ba92f66a90214b8e67b
Source branch: test/hepta-normal-core-cache-continue-20261104

The original workflow is preserved byte for byte outside GitHub's active workflow directory. Its sole original parent 103e4bcb3a6fbce57943a0c7c339d1d48808ce69 is already reachable from integration base c82644c7f94f63512cb3123c2a3565181d7e90e5.

This head-only continuation composes the reviewed original producer with the consumer's byte-identical import validators and immutable seed pins.

The new producer binds the prior failed build, artifact hashes, actual import receipts, original input files and retained script identities before its own build.

It preserves the original target, full runfiles and normal test configuration while performing only a bounded build. Original consumer native execution is removed from this build-only harness, so it provides no native result.

Stopped-cache packing and upload remain data-only, with the complete-build and partial-build outcomes recorded independently.

This consolidation retains the complete original history and inactive source. The authored checks and pinned historical artifacts are not current execution evidence. MANIFEST.json records the original Git and byte identities and the completed source review.
