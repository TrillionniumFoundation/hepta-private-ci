# Offline nextest coverage accounting

This research tool compares an independently pinned capture with its binary inventory, complete test list, policy list, hash partitions and JUnit reports. It uses Python 3.11 or later and the standard library. It reads only files supplied for review, prints a summary and never runs Cargo. No test selection, CI workflow, retry settings or release conditions are changed.

Run the in-memory format examples in this directory.

```sh
python3 -B -m unittest -v test_nextest_coverage.py
```

To review an existing capture, supply three SHA-256 pins obtained from the original producer through a trusted channel. Include the actual archive when available.

```sh
python3 -B nextest_coverage.py "$CAPTURE_DIR" \
  --archive-sha256 "$ARCHIVE_SHA256" \
  --context-sha256 "$CONTEXT_SHA256" \
  --capture-sha256 "$CAPTURE_SHA256" \
  --archive "$ARCHIVE_PATH"
```

Omitting the last argument sets `archive_bytes_checked` to false. A completed diagnostic exits 0 even when some terminals are missing. Invalid inputs exit 2. Neither status is a CI decision. The checker cannot authenticate a producer or prove that a command actually ran using only a manifest. Establish provenance separately.

## Input contract

The capture manifest is a research convention. The list JSON and JUnit XML are nextest output. Use the same archive, tool version, profile, runtime helpers and execution environment for the entire capture. A collector should retain the original immutable archive bytes, hash before and after each operation, and bind the exact invocation and its output to one run. Do not reuse an old XML report.

`capture.json` has integer `schema` 1, an `identity` object and an `events` array. Its exact byte digest is the capture pin. The context pin is SHA-256 over the UTF-8 bytes of Python `json.dumps(identity, sort_keys=True, separators=(",", ":"))`. Keep identity fields stable for all events. Required fields are listed below.

| Identity field               | Meaning                                                                                |
| ---------------------------- | -------------------------------------------------------------------------------------- |
| mode                         | Origin label such as local-positive-fixture                                            |
| archive_sha256, archive_size | SHA-256 in lowercase hex and byte length                                               |
| producer                     | Argument array starting with cargo, nextest, archive and including --archive-file PATH |
| profile, filters             | Profile string and common selection argument array                                     |
| partitions                   | Positive integer N                                                                     |

Include additional identity fields for the source revision, target, features, lockfile, build settings, helper digests, runner version and policy configuration as appropriate. The context pin covers them as supplied. The diagnostic does not infer compatibility of two build environments from the list alone.

Each event contains `name`, `sha256` over the supplied file, `archive_sha256`, `context_sha256`, `argv` as an array, integer `exit`, and `partition` set to null or the exact string `hash:i/N`. Preserve raw digests separately if redaction is needed. For this adapter, list commands begin with `cargo nextest list --profile PROFILE --archive-file PATH --message-format json`. Run commands start with `cargo nextest run --profile PROFILE --archive-file PATH`. Append the following arguments in order. FILTERS denotes the expanded common array. The archive path in recorded invocations is the producer's path, which may differ from the reviewer's copy.

| Capture filename | Subcommand | Additional arguments                        |
| ---------------- | ---------- | ------------------------------------------- |
| binaries.json    | list       | --list-type binaries-only                   |
| all.json         | list       | --ignore-default-filter --run-ignored all   |
| selected.json    | list       | FILTERS                                     |
| plan-i.json      | list       | FILTERS --partition hash:i/N                |
| result-i.xml     | run        | --no-fail-fast FILTERS --partition hash:i/N |

Use one-based indices from 1 through N. The producer must collect each run's JUnit output separately. Optional fields such as UTC start/end timestamps and original digests can be retained. A missing run event or report appears in `missing_reports`. A missing reference list prevents reconciliation. This narrow adapter expects these exact argument shapes and standard Rust tests, with one JUnit suite per test binary. Other invocation forms, setup-script reports and incomplete XML require separate handling. Compatibility with each nextest version needs an actual capture.

## Invariants

The full list must expand every binary. The key is the pair of binary ID and exact test name. When a selection excludes an entire suite, its case list may be empty. The checker recovers that suite's denominator from the complete catalog, then counts suite exclusions, ignored attributes and filter mismatches separately. An ignored test explicitly selected by policy remains eligible.

Let S contain the eligible keys. Each partition list must agree with the base policy apart from the partition mismatch. Summing membership indicators across plans must give one for every key in S and zero elsewhere. This checks observed membership without guessing the runner's hash function.

Each JUnit case has to belong to the corresponding partition. A recovered retry adds one or more attempts to a single case. A skipped result is reported separately and leaves execution coverage incomplete. Missing cases are counted and the sorted missing-key set is hashed. Failure and error are terminal outcomes. The checker reports execution coverage separately from all selected cases passing. A zero-case selection cannot yield `all_selected_passed=true`. For a truncated run without a catalog, `partial_report` reports only the unconfirmed count and leaves coverage unknown.

## Format references

- [Nextest archives](https://nexte.st/docs/ci-features/archiving/)
- [Machine-readable inventories](https://nexte.st/docs/machine-readable/list/)
- [Test metadata and skipped suites](https://nexte.st/rustdoc/src/nextest_metadata/test_list.rs)
- [Hash partitions](https://nexte.st/docs/ci-features/partitioning/)
- [JUnit reports](https://nexte.st/docs/machine-readable/junit/)
- [Quick JUnit retry representation](https://quick-junit.nexte.st/rustdoc/src/quick_junit/report.rs)
