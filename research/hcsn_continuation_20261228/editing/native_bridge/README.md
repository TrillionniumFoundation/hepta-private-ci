# Native event bridge evidence

The prescribed run is complete: **45/45 native checks, 16 complete projection
rows, 30/30 independent saved-data checks and 25/25 artifact collection checks**.
Read [RESULT_ZH.md](RESULT_ZH.md) for the behavior, results, actual costs,
retained failures and remaining production boundary.

- [Baseline integration audit](INTEGRATION_AUDIT_ZH.md) and its
  [source identities](SOURCE_AUDIT.json).
- [Frozen protocol](../../../../tools/hcsn/editing_continuation_20261228/native_bridge/PROTOCOL.json)
  and [pre-run source freeze](FROZEN_SOURCES.json).
- [New tiny producer and saved 0.1B provenance](fixtures/PRODUCER.json),
  [independently pinned cases](fixtures/CASES.json), original Float32 arrays and
  explicit old/new ACT projection artifacts in `fixtures/`.
- [Native stdout](native_qualification/stdout.json),
  [execution record](native_qualification/EXECUTION.json),
  [stderr](native_qualification/stderr.txt).
- [Independent mathematical review](INDEPENDENT_REVIEW.md) and
  [saved-data recomputation](SAVED_MATH_REVIEW.json).
- [Initial offline build failure](build_1/BUILD.json) and
  [locked successful build](build_2/BUILD.json).
- [ROG originals](ROG_ORIGINALS.zip), [exact archive index](ROG_ORIGINALS.json),
  [transfer version/chunk records](ARCHIVE_TRANSFER.json) and
  [collection verification](COLLECTION_VERIFICATION.json).

No further scientific run is needed to inspect this result. A read-only artifact
verification can be run from the repository root with a **new** output path:

```sh
python research/hcsn_continuation_20261228/editing/native_bridge/verify_native_collection.py --output /tmp/native-collection-review.json
```

It reads and hashes saved bytes only. It does not import a model, run a native
binary, generate targets or train weights. The pre-run tool README remains
unchanged under its original source pin; this evidence README records outcomes.

## Review and publication stages

All changes are isolated to the two `native_bridge/` directories. Suggested
review groups keep the implementation small: wire contract (172 lines), driver
and actual consumer (204+193), then producer and native qualification (184+357).
The generated Cargo.lock is mechanical. Evidence and reports form a separate
publication group. These are review groups, not a claim that every intermediate
partial source group is independently buildable.

The original 165 Rust source/manifests are byte-identical in the capsule; the
generated small workspace is explicitly separate from the production workspace.
Original BP/PFT handoff and authoritative owner contracts remain untouched.
