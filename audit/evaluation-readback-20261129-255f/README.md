# Original evaluation readback qualification

Source base: 3069c3dfc115705fd38ec51ceb09caa9d81a1bda.

The change adds owner-confirmed historical consumption and private evaluation computation while preserving the ordinary fresh-consumption path. Fresh evaluation uses the original successful CAS acknowledgement without an extra load. Historical readback never authorizes another provider release.

The first draft passed 125 tests but independent review found an added fallible-read window. A new regression case failed on that draft with Holdout(Store(Indeterminate)); it passes after the fresh-ACK correction. The archive retains the initial test import compile failure, the actual failing regression, and the source before correction.

Final original package gate: just test -p codex-hepta-intelligence-eval, 126 passed, 0 skipped, default features, 5.269491 seconds command / 0.687 seconds tests. Original just fix -p codex-hepta-intelligence-eval passed in 13.534481 seconds; all 10 source pins stayed unchanged. No tests were rerun after fix.

Archive: 92303 bytes; SHA256 4a4bea4bbc24786b1f5ba7ecb5f273d6cd8b215196a23633b14e6210e143c43b; Git blob 90b041da886e725e3832435e2a0e0d4920de15f7.

The archive includes original logs, source pins and complete final source. This is a prerequisite for durable evaluation, not a durable provider release, retained-input/result journal, production provider, qualified adoption or live learning result.
