# Ordinary caller and frozen host timing on b1b0f309

[已验证] The published five-program bundle came from the 1,094-pass joint tree. This controlled caller session and phase 240 differ only in the caller and session report. All 14 captured output pairs matched. Of 66 caller markers only the remaining window reading differed. The verifier checks three session bindings, one submission, the dispatch hold, restart, subsequent delivery, denials and the final depths 1 and 0. The test ran 307.38 s. Relay validation and caller exit are recorded separately.

[已验证] Eight host-side groups of eight ordered clock readings were placed around preparation, child launch, relay return, child return and reopening. The frozen ROG system monotonic offset from phase 250 was consistent with every sampled wall-clock point. First-to-last group readings were about 308.804 s apart. Relay return to child return was about 299.977 s. The two groups surrounding reopen were about 382.83 ms apart. These values describe observer locations, including scheduling overhead. They are neither network service time nor throughput.

Run `sha256sum --check SHA256SUMS` and `python3 -IBO check.py` for offline verification. The original controlled run required the pinned fixtures, five executables, separate receiver and local provider. The frozen coefficients are included, with their prior digest and the earlier session for comparison.

[未解决 / 纯概念] Clock mapping across machines, continuous bounds, independent authorization, real adoption and production readiness remain unverified.
