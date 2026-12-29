# Fixed-main census: completed local artifacts

Commit: `26b5b860643ba82f8ce475b364257d4a92e355b2`
Tree: `a474b0d5f624ec256488648ec7c3bd5122c76e6d`

- Tracked files: **22,789**; Git trees: **3,159**.
- Declared UTF-8 suffix/size profile: **19,777 paths**, **18,902 unique blobs**, all read and Git-identity verified; unresolved **0**, nontext **0**.
- Unique text bytes: **223,419,794**; including duplicate paths: **230,202,339**.
- Keyword index: **3,132 paths**. Overlapping topic counts: HCSN **1,437**, parameter field **97**, weight editing **1,198**, cell system **270**, HIA **519**.
- Outside the declared suffix profile: **3,012 paths**, metadata inventory only. This includes text formats such as `.sql`, `.bazel`, and `.snap`.
- The final invocation elapsed field is **173.990927918 seconds**; it is not total elapsed time across all resumed invocations. Four completed stages and the earlier interruption are retained.

## Archive completion

- Valid metadata cache, four-stage log, interruption record, exact torn line 14,998, and postprocessing event history are compressed and read back successfully.
- The malformed metadata line is preserved separately; all 18,902 blobs have complete valid metadata records. It is not a missing source object.
- The 7,531,112-byte uncompressed cache and the 1,514-byte stage log were removed after archive verification. The small original interruption JSON remains for provenance.
- Earlier process stall, torn metadata, ENOSPC archive failure, and the offline recovery failure remain explicitly recorded.
- `CURRENT_CENSUS.json`, the topic index, and the text manifest are unchanged. No repository source bytes were reread during compaction.
- This stage only finalized local files; it does not certify a remote GitHub push.

## SHA256

| File | Bytes | SHA256 |
|---|---:|---|
| `CURRENT_CENSUS.json` | 11892 | `8a323ce6d0280514192d15e6c2eb036586d3710a20a24e356162e9edb3069230` |
| `CURRENT_SOURCE_INDEX.json.gz` | 261511 | `d1da579a7dfcf1ed107aabd21bb5cbe610ded92d1fae9c31b6aacca9646f422e` |
| `CURRENT_TEXT_MANIFEST.json.gz` | 1613671 | `4b06b7d7a85a100293463576961d674ba0903bddad6e2d22270a342dda9524cc` |
| `CURRENT_SCAN_CACHE.jsonl.gz` | 1474187 | `c0042b7e3f42aa25bc531797b353f16a30703648d23ce08f006de66ce0b73744` |
| `CURRENT_SCAN_STAGES.jsonl.gz` | 353 | `1a3e1b6496e15dcf0608da420da2288569a4fa4ec0a7f1cfe0b52a6cd411573b` |
| `CURRENT_SCAN_INTERRUPTION_001.json.gz` | 725 | `d1180fb4f28b6fdebd0cd3dfdc26b22754b854d4343e0fd9c201e2f455286fc4` |
| `CURRENT_SCAN_TORN_LINE_14998.txt.gz` | 386 | `56eec0bc8fe586741cf8904e9bd49d2334509d19d32f5a05b0f0b473a2db95b3` |
| `CURRENT_SCAN_POSTPROCESS_EVENTS.json.gz` | 440 | `f2cc4b87ee8103ede8bf4c5dcbbb6c9cd02d20e1cdf1cb8f28a06a9f69541daa` |
| `CURRENT_SCAN_CACHE_COMPACTION.json` | 3091 | `8e17708a23212d5273d5e19957df428325b084bc7c58bc501e7ff012b784e011` |

## Scope

This is a complete fixed-tree inventory and completed byte scan within the declared UTF-8 suffix/size profile. Keyword matches guide targeted semantic review; they do not prove every file correct or close every HCSN research blocker.
