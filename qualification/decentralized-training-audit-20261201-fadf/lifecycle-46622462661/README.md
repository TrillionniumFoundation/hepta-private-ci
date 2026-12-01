# Lifecycle run 46622462661: independent artifact readback

The original artifacts and complete connector-decoded job logs were independently read without executing archive contents, native binaries, models, or benchmark data. The corrected reader exited 0. Original job failures remain failures.

## Observed results

| Scope                            | Actual result                                                                        | Evidence boundary                                                                                                                                 |
| -------------------------------- | ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Engineering artifact 15472304556 | 14 members, all 13 manifest entries match                                            | Original ZIP 24,620 bytes; SHA256 `eb4637492a3d0af075ce45c28defbbf3bec3e48f82659c68409f11029434f631`                                              |
| Study artifact 15473745808       | 2 members, its 1 manifest entry matches                                              | Original ZIP 1,023 bytes; SHA256 `ed6e9372faf82f23b39fa733455d5cbce67a6a03776ac303aa73e802f73e6a2f`                                               |
| Source                           | All 116 selected files match raw Git objects; SOURCE_AFTER equals the before mapping | Exact commit `d5acca8197dd15a078d6f4a68a91ec93306b6133`, tree `35721f92935a3288ff776ab3eaf6bf1dffc9216a`; source archives hashed without decoding |
| Native tests                     | 243 unique binary/test pairs PASS; 0 skip, 0 retry                                   | This is the original 243-test package invocation, not the separate 250-test qualification                                                         |
| Python controls                  | 3 PASS before engineering commands                                                   | No native or model execution by these lifecycle controls                                                                                          |
| Release examples                 | 3 built; 0 executed                                                                  | BINARIES.json retains producer digests only; no ELF bytes are present for independent binary hashing                                              |
| Closed study                     | Exit 3, blocked_consumed_final                                                       | No data download, benchmark input load, final decode/score, archive-source hash, native command, adoption, or reward                              |
| Kernel router job 142555468397   | Exit 128 before toolchain or study execution                                         | Missing fixed formatting-base object `6c268010bb34198b89723f32738c968ea856de3e`; no study artifact created                                        |
| Router job 142555468744          | Exit 128 before toolchain or study execution                                         | Missing fixed formatting-base object `3d33174a7d2d50c80b666f86000c10c3aec736f3`; no study artifact created                                        |

The four engineering command receipts match both the artifact and the full job log, in this order: native tests with retries 0, release build of three examples, package format check, and unchanged-source check. All four exited 0. Command CPU values have child-process scope; complete wall time encloses them. They are not training costs or a speed comparison.

All four original log gzip byte identities and decoded UTF-8 identities match their containers. GitHub artifact API identity, run, head, name, size and ZIP digest also match. This is a selected-source readback, not a full dependency or executable snapshot.

## Reader and retained correction

`verify_readback.py` uses only Python's standard library and read-only Git object commands. It uses explicit checks, not Python assert, and creates its output exclusively. Run it with the evidence files in the same directory and a local Git object store containing the fixed commit:

```sh
python3 verify_readback.py --repo /absolute/path/to/repository --output /new/path/READBACK.json
```

The first reader attempt rejected the nextest PASS ordinals because it did not accept the padding spaces used for ordinal 1 through 99. Its exact source and failure receipt are retained. The corrected reader accepts that formatting, still requires all 243 ordinals and unique binary/test pairs, and passed against the same unchanged original bytes. This was a reader correction; no qualification, native test, model, or scientific experiment was repeated.

`READBACK.json.gz` is a lossless container of the actual successful readback, with per-file Git blob and SHA256 identities. `VERIFIER_INITIAL.py.gz` and `VERIFIER_INITIAL_RESULT.json.gz` retain the initial reader and failure. `PUBLISH_MANIFEST.json` records the publishable files and gzip/raw relationships. Original source-archive contents were never decoded by the reader.

[Official evaluator contract](OFFICIAL_EVALUATOR_CONTRACT.md) is a separate read-only source review. It admits no tasks and does not turn these engineering checks into scientific qualification.
