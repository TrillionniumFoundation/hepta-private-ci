# Desktop all-feature build and two test groups

[已验证] Source 00c9be7e1f92415f6c8d7b52ccc6c1e1252b4f5c with OpenSSL 3.5.9. Source identity checks covered 5,695 working files plus the index of 36,222 historical evidence paths. The earlier lookup failed and the original 390 outputs were unavailable. A fresh build checked target paths and features for all 26 packages. Check, build and test compilation produced 504, 37 and 503 workspace artifact records. We verified 389 test executables plus the node CLI including archive readback. The binary archive stays on the original host. The verified.json tests_run field describes the build before execution. Listing produced 6,330 test entries including 122 marked ignored.

| Original selections | Passed | Failed |
| --- | --- | --- |
| First ten | 7 | 3 discovery cases |
| Next 28 | 27 | second packet on the NPQ6 witness selection case |
| Separate 28 data availability selections | 27 | signed discovery plus RS reconstruction |

All 66 selections are distinct. Both host wrappers exited 1. No retry altered this outcome. The native route matrix emitted 15 cold reopen records per role. The configured transport matrix completed 15 erasure pairs. The discovered matrix emitted 12 before an I/O wait failure and an assertion reporting 3 against expected 8. Those twelve records are partial observations in one failed test. Configured versus discovered application accounting was 2,856 versus 6,564 bytes and 8 versus 16 connections for the same 1,101-byte fixture. This counts reported application fields and excludes wire headers. No production throughput is inferred.

Use `sha256sum --check SHA256SUMS` then `python3 -IBO check.py`. The initial offline analysis incorrectly expected every erasure case to publish a replacement. The included upstream matrix explicitly publishes only on FIRST and NEXT. The corrected check requires exactly slots 1 and 3 and no others. Test transcripts and results are unchanged. Encoded files are base64 over zlib JSON. The three compiler stderr logs replace home paths. Original hash anchors are preserved. The workspace rows were extracted from original Cargo event streams. Host scripts require their original data layout.

[未解决 / 纯概念] Five native failures, full regression, main integration, target platform coverage, external acceptance and production migration remain open. These records do not attribute all deadlines to a single cause.
