# CMOV fixed-gain evidence and reproduction

The final independent result is [CMOV_REVIEW.md](CMOV_REVIEW.md), with exact identities and machine-readable checks in [CMOV_REVIEW.json](CMOV_REVIEW.json).
The fixed scalar native refinement and frozen workload pass. The evaluation is self-baseline, unchanged, with no adoption or proved optimization benefit.

## Retained original evaluation bytes

[EVALUATION_ARTIFACTS.json](EVALUATION_ARTIFACTS.json) binds compressed and original byte lengths and SHA256 values:

| Archive | Retained content |
|---|---|
| [measurements.json.gz](measurements.json.gz) | Original 2,020,651-byte measurement artifact |
| [full_cost_ledger.json.gz](full_cost_ledger.json.gz) | Original 1,481,701-byte selected cost ledger |
| [measurements_read_pages.json.gz](measurements_read_pages.json.gz) | All 31 original read-page reports |
| [cost_read_pages.json.gz](cost_read_pages.json.gz) | All 23 original read-page reports |

The page contents concatenate to the original artifacts without numeric reserialization. Original SHA values also match the retained [evaluation receipt](evaluation_receipt.json).
The frozen review retains historical `/tmp` observation paths; the archives above are the repository copies used now.

## Read-only reproduction

Python 3 standard library is sufficient. From the repository root, choose an output directory distinct from this evidence directory:

```sh
python3 -B research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/CMOV_MEASUREMENTS_REVIEW.py --output-dir ./cmov-recheck
python3 -B research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/CMOV_FINALIZE_REVIEW.py --output-dir ./cmov-recheck
```

The first command independently recomputes the guarded six-word mathematical ABI and checks every recorded native/VM observation. The second verifies exact retained bindings, all four gzip/raw identities, verbatim page reconstruction, cost accounting and agreement with the frozen final review.
Both commands read repository inputs relative to their script location and write only into the requested output directory. They do not call a compiler, solver, VM, native library or remote service.

Successful output includes `CMOV_REVIEW.recomputed.json` and `PORTABLE_RECHECK.json` with `status=substantive_fields_identical`.
Only historical/current input locations, checker source hashes and the additional explicit gzip/page verification metadata are excluded from that equality; all substantive proof, numerical, count and cost fields must match.
The retained [PORTABLE_RECHECK.json](PORTABLE_RECHECK.json) records the actual read-only reproduction performed for this publication.

[PORTABLE_CHECKER_PROVENANCE.json](PORTABLE_CHECKER_PROVENANCE.json) retains the original checker hashes and explains the I/O portability changes. The original final review JSON/Markdown bytes remain unchanged.
[CMOV_BINDING_PRECHECK.json](CMOV_BINDING_PRECHECK.json) preserves the earlier proof-only review stage; the final review resolves its then-pending measurements and cost material.

The 512 distinct inputs were exercised once per arm: 798 returned native calls and 226 abort probes in total. The separate 1,024 VM cases and this read-only reproduction add no native cases.
The unscoped cost prefix and null external/model costs retain their original limits. This package does not establish a production seven-role network or RSI benefit.
