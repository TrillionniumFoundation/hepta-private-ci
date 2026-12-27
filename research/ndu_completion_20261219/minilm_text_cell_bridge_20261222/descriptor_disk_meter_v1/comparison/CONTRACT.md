# Fixed read-only meter comparison

This is one comparison on the frozen existing root, not an additional MiniLM case or a new Cargo attempt. It consumes the old and new exact meter definitions from source-increment bundle 6b059433ae51ec85f39efce8d15d5d755604c0c5.

The request contains all three source payloads (the inherited byte_inputs helper and both meters). Their bytes and SHA are hardcoded by the runner. All three are compiled before any module-definition exec. The original source_v3 freeze, all 24 sources, and the actual desktop Python executable are fully read before and after. No Owner is imported or invoked.

Execution order is fixed: original strict whole-root scan once, new strict whole-root scan once. Both use the inherited two license exceptions and the original free-space/entry/depth/disk ceilings. Each scan's complete or failed prefix is saved in the result even if its call raises. Both directory count and non-directory count, logical byte sum, vanished count, canonical ordered nine-field metadata SHA, socket list and license identities must agree; vanished must be zero. The two wall times are observations, not a speed threshold or a substitute for semantic equality.

The canonical digest order is the inherited DFS order: directory identity, sorted files, then sorted directories. It is not claimed to be one global pathname sort. The comparison does not hash Cargo artifact contents or authorize their reuse. A separate post-closure full-content admission is still required.

The controller only writes its bounded JSON to stdout and flushes it. Root must retain H output outside the measured root. Reads may have ordinary filesystem atime/cache effects; the program performs no create, write, chmod, rename, unlink, compilation, subprocess, Owner.run, network or model operation on the filesystem.

The H request template is non-dispatchable until Root sets the input approved flag. Expected controller Python is the observed /usr/bin/python3.12, 8,014,048 bytes / 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a. Request: H300, work240/final280, memory512MiB, CPU100%, nice10. Input is 41,663 bytes before the single approved edit; stdout is capped at128KiB. A nonzero H or incomplete original stream never becomes accepted solely from a result.complete field.

No Python syntax command, scan, H, Cargo, test, model or candidate has run while preparing this source package. Actual fields are null.
