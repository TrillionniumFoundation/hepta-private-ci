# Repository coverage continuation

This directory records immutable source coverage and a bounded semantic continuation.
The audit is [AUDIT.zh-CN.md](AUDIT.zh-CN.md). It does **not** certify every repository
line, every branch, or any new learning/adoption result.

## Immutable inputs

- Base: 26eb2d635916be55600fdd1c47cc4d07d24e2805.
- Earlier reviewed increment: 48370c50f61ca13cba5eb4d33c0f5df3a7fd13bf.
- New frozen endpoint: bf0c17bac93e3cabe991dc5b399316f579554117.

All referenced objects must already be present in an authorized local Git object
store. No script fetches private historical assets or writes Git refs.
The repository's current-tree private-evidence exclusions remain in force.

## Reproduce without executing repository programs

Use a new output directory. Python 3.14.4 was used for the recorded inventory;
AST acceptance can depend on Python version. JSON structural parsing is Python's
parser, not a full schema/canonical/duplicate-key validator.

```bash
python3 inventory.py --repo /path/to/authorized/repository --prior prior_missing.json --output /path/to/new-byte-review
python3 review_evidence.py --repo /path/to/authorized/repository --ledger evidence/SOURCE_REVIEW_LEDGER.json --output /path/to/new-semantic-review
```

The inventory recomputes the Git blob identity and SHA-256 for every distinct
blob in the three snapshots. Its elapsed_seconds is observational and will differ.
The semantic checker verifies the exact recorded source objects and 22 retained
source/input bindings, then reproduces two explicit rational/integer counterexamples.
It does not reproduce scientific model trajectories or claim fresh confirmation.

## Evidence files

- tree_*.jsonl.gz: complete path/object identities per immutable snapshot.
- object_bytes.jsonl.gz: complete-byte SHA-256 and limited machine structure.
- prior_missing_recovered.jsonl.gz: status of each of the original 2,129 missing paths.
- candidate_index.jsonl.gz: keyword/headings screening only, not semantic completion.
- SOURCE_REVIEW_LEDGER.json: exact full-text, selected-line or selected-field review.
- REMAINING_RESEARCH.jsonl.gz: paths without new semantic review in this continuation;
  earlier reviews are neither erased nor guessed from file snapshots.
- RETAINED_RESULT_BINDINGS.json: existing result/source identity checks, no new run.
- EXACT_SCOPE_CHECKS.json: two narrow exact-arithmetic checks.
- STRUCTURAL_ERRORS.json: the preserved incomplete historical JSON.
- API_COMPARE_BINDING.json: GitHub comparison versus exact Git diff path set.
- LITERATURE_VALIDATION.json: four primary publication pages opened and their limits.
- MANIFEST.json: file byte counts, SHA-256 and independently computed Git blob IDs.

A filename or keyword scan cannot establish that a claim is true. The report
keeps numerical validity, source implementation, real execution, independent
adoption and cost-adjusted capability improvement separate.

## Large generated indexes and CI evidence

Four generated gzip indexes are transported as parts no larger than 448 KiB.
ARCHIVE_PARTS.json binds every part and the unchanged whole bytes. Reconstruct
only into a new output directory before opening the original gzip indexes:

```bash
python3 reassemble.py --root . --output /path/to/reassembled-indexes
python3 run_blob_policy_audit.py --repo /path/to/authorized/repository --base bf0c17bac93e3cabe991dc5b399316f579554117 --head 2c8e5af29ce057a37f27527e502de4d07b3196a3 --out /path/to/new-ci-review
```

ci_blob_policy/ preserves the actual 4f4f2a6 failure, 42a5717 success, and 2c8e5af success.
The scientific review counts above are separate from this additional CI review.
The original T3 archive is retained and allowed by its exact existing policy entry;
this audit changes neither the policy nor its allowlist.

The later 2c8e5af CI check also preserves the T4 archive's exact-path allowlist and
actual original-checker receipt. This additional CI endpoint does not expand the
three-snapshot byte census. The subsequently observed main 0de78184cdf6892155b0ca6e9b15789409c3c99c
is not a fourth full-tree census; its 40 changed paths have a separate byte and semantic addendum.

## Later frozen HCSN increment

Section 12 separately reviews the 40-path bf0c17-to-0de78184 increment. The 10 full-text
and 3 selected-field records do not alter the earlier 30-record ledger. Replay only
source identities and stored JSON/NPZ byte bindings, without running scientific code:

```bash
python3 review_latest_increment.py --repo /path/to/authorized/repository --output /path/to/new-LATEST_RESULT_BINDINGS.json
```
