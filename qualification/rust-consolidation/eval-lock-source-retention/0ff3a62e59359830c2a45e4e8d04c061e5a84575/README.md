# Eval lock source retention

This source-bound archive preserves all 12 paths changed by ordinary Rust source commit `0ff3a62e59359830c2a45e4e8d04c061e5a84575` relative to its sole parent `a32d73f00cfc292ff1ed4ac5cef958ca9f238020`. The manifest binds original paths, modes, Git blobs, SHA-256 hashes and relocated paths.

The four original diagnostic inputs retain their exact 127-case census, platform and toolchain assumptions, guarded source tree and event context, closed dependency/Bazel action checks, paired child-lifecycle log parsing, and 21 uncached full-suite runs. Their workflow resides inside qualification data and does not become an active GitHub workflow. The current required checks remain unchanged.

Rust originals use the `.rs.source` suffix to preserve exact historical bytes under repository formatting. Restore the manifest's original paths in an isolated checkout of the original source commit to replay its original experiment. The nonce-based registry and its tests remain available here for historical review; the current implementation uses a private non-Clone, non-Copy lease owned by its RAII guard.

Current product behavior and tests are preserved by a separate reviewed patch: the two backend ownership contracts, eight deterministic descriptor-lifecycle tests, and registry origin, failed-unlock and child/poison checks are adapted to the current implementation. The original nonce-exhaustion scenario does not apply to the current lease representation. The archived source is not by itself evidence of a current native pass or of completed branch retirement.
