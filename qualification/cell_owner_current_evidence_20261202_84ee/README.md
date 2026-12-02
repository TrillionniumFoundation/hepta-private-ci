# Preserved native evidence for the current Cell owner export

This artifact-only stage accompanies [source PR #7965](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7965).
It adds no Rust code and does not rerun or reinterpret the frozen native results.
Source-stage packaging commit: `1ffbd1abfaf8eb66f49574e19a591393db9e435d`; its Rust tree is identical to `fa54076c9cafffd1901b067ba73dec9c41cc7590`.
The complete original qualification remains visible at [the immutable source commit](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fa54076c9cafffd1901b067ba73dec9c41cc7590/qualification/cell_owner_current_export_20261202_84ee).

## Results and limits

The tested source was `8abbc6f3fce9344ca75770bbfa2d896ada61bcee` with Rust 1.96.0.
The focused export gate passed 5/5; the complete `codex-hepta-neuron` package passed 287/287, with no skipped tests.
All 169 captured inputs were unchanged throughout each native gate.
The final scoped fix and formatting passed; production bytes stayed identical and two test files were formatted.
No tests were rerun afterward. The archive retains real setup, staging, and packaging failures.
This proves the tested local current-Cell-export behavior, not a signed proof, Neuron V2 bridge, online learning, or reward eligibility.

## Exact archive and directly reviewable scripts

`raw_evidence.tar.gz` is a deterministic, lossless archive of all 42 tracked qualification files from `fa54076c9cafffd1901b067ba73dec9c41cc7590`.
Original uncompressed bytes: 236,631. Archive bytes: 63475.
Archive SHA-256: `8177da37a41e8b71c8484435e7429f2a5ea5a82fb01bfe021b67695a104583bd`.
`MANIFEST.json` gives every original path, length, and SHA-256; its source commit identifies the original bytes, not this new README.
The original `run_native.py`, `run_finish.py`, and `DESIGN.md` are also present as unchanged plain text for review.
The two Python files record exactly how the original tests and final fix/format were run; no executable logic is hidden solely in the archive.

## Inspect and restore

```sh
sha256sum raw_evidence.tar.gz
tar -tzf raw_evidence.tar.gz
mkdir restored
tar -xzf raw_evidence.tar.gz -C restored
```

Before publication every archive member was re-read and checked against its manifest length and SHA-256.
The original filenames and raw log bytes are preserved; no failed result was removed or converted to a pass.
