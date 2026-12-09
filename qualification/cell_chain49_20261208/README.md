# Published cell stack: first 49-package native gate

**Result: FAIL.** 4,070 executed, 4,056 passed (one slow), 13 failed, 1 timed out, and 31 separately skipped. This is one frozen full 49-package selection with default features and default targets. It is not an all-workspace, all-features, concurrent-reliability, model-quality or production-adoption qualification.

## Reproduce which code was tested

The immutable source parent is [31932cc3398f709b028aef4127f94fdfb36a92ff](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/31932cc3398f709b028aef4127f94fdfb36a92ff), based on #8216 3ade4c445f1994baae54ef4988320e32a5e3a98a. Its whole Git tree is 7c25dea08dbc2f50b13817ddf58f753a9a28d5e9, its codex-rs tree is 5c376849449b492ed264e5fe6324c39d4acaa004, and its scripts tree is 901ed32bfabb3bf61f82d48c068085926f2c4ea8. The source parent combines published #8215, #8218 (includes #8213), #8220, #8225, #8228, #8232, #8223 and #8227 with #8216. It does not include C5-A, later continuation candidates, the paused eval-seal variant, or the unadopted CI-cancellation experiments. The original tests ran before the checkout commit was published; the assembled source trees are independently verified against those frozen at the time of execution. See EXACT_COMPOSITION.json for 59 precise source/policy overlays and nine prior qualification subtrees.

The gate rebuilt/verified the contents of 10,509 codex-rs and 261 scripts files. A later independent materialization proved that a root-level compiler input, docs/modules/MODULES.json, was not included in that positive source manifest; it *was* present in the actual 49-package source, with the same bytes as fixed #8216 (Git e4a5965a06b0af917130bd929158e714684a91bc; SHA256 be10ee569a0a12c94631e0d5f25e5ee627b337369e8bccf5b75f236c98d444a5). The explicit include audit is not a hermeticity proof for build scripts, environment or all inputs.

## Original execution and costs

Original immutable plan SHA256 14536036743540141b8323f9b42db39f4377b66daea040613204d59e73b9edf1. The first preparation request had unknown history; a separately recorded future-execution fence preceded replacement of that preparation. The actual compile/test gate had one identity, 1a25810be18-e37d-1ea94. Cargo nextest listed actual binaries (--locked --offline) before just test. The original local profile, one behavior thread, zero retries and original per-case timeouts were fixed in advance. Compile/list: 499.438s wall, 920.023s user, 146.338s system. Original just test: 724.322s wall, 260.195s user, 36.469s system. Nextest itself reported 721.129s. Gate wrapper 1245.143s. Fixture-internal model/training calls are unmetered; no claim of zero such calls or of independent model trials.

The original wrapper looked for JUnit under CARGO_TARGET_DIR and did not find a fresh file there. Independent sealing located the actual 848,659-byte JUnit under the owned source/codex-rs/target/nextest/local/junit.xml, in the original test command's wall-clock window, with 4,070 cases; SHA256 e53b2a244adc96ed63a75424c69f8f6730b54716832f1b46e747f366e0a47f27. The unchanged 147 actual binaries (9,111,229,608 bytes) were independently copied and digest-verified before releasing the cache. These binaries are not included in Git. The 3,099,600-byte native-49-originals.tar.xz (SHA256 910e835ce47db17a059aacd099bde4b5638065240df204133f61d33d675e54d8) holds 63 original/control/evidence files, including complete logs, exact binary identities, the JUnit, full failure excerpts and manifest. No tests were rerun for its sealing or publication.

## What the failures establish

| Original case(s) | Observation | Open question |
|---|---|---|
| 401–403, Agentd native capture | SQLite code 778 (write IO error) during fixture setup | Exact OS cause is not established by this message. |
| 1570, 1620, 1621, 1624, worker-host | Missing source product CLI binary/expected executable variable in this materialization | Build the actual locked-source codex-cli product with known identity. |
| 1618, 1619, 1622, worker-host | Mock server observed no expected request | CLI preflight is a plausible shared explanation, not the error actually reported in these three cases. |
| 2395, matrix-store | Original deadline after 60.190s in a 10,000-delta integration test | No original final assertions or complete-state evidence. Do not raise the deadline to relabel it. |
| 2432, matrixd | Unavailable during the control fixture | Hard-coded temporary paths exist, but the observed error is nonspecific. |
| 3977, 3979, supervisor | OS error 122 (disk quota exceeded) in paired-process fixtures | The failure is real on the tested host; an alternative private fixture root must itself be validated. |

A separate scoped repair may check the same 13 non-timeout cases with the identity-bound external CLI and a short private fixture root; its future results do not replace this first gate. Separate SQLite profiling is also not a successful Rust rerun. See FAILURES.json for names and original messages. There were no changes to an ordinary host default or product authorization in this evidence commit.
