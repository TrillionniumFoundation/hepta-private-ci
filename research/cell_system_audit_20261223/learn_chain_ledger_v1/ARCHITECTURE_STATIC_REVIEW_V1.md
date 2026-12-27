# Chain ledger independent static review — draft V1

Status: ONE_REQUIRED_PRECISION_CORRECTION before claiming the stated global operation-uniqueness property. No module import, artificial qualification, Rust, model/native or dataset execution was performed. The three new files and inherited exact_metrics.py were read in full.

## Required correction

chain_ledger.py lines 62–64 checks failure_receipt_sha256 only for SHA shape. It never adds that receipt to seen_receipts; failure records contain no invocation identity. Only successful owner-load/forward/next-use claims pass through fresh_claims at lines 119/130. Consequently two distinct units may close with the same CONFIRMED_FAILURE or UNRESOLVED failure receipt, or a later successful claim in another unit may reuse that receipt without the checker rejecting it. UNRESOLVED correctly blocks its own unit, but does not reserve that operation globally. This contradicts the contract's unqualified statement that every original operation invocation/receipt is used once across the entire ledger.

This is a paper control-flow counterexample, not an executed test: close a valid generation-one FAILED_NO_CANDIDATE record with no work fields and failure receipt F; close another unit's valid generation-one failure with the same F. Both have claims=[], so neither updates either uniqueness set. Alternatively a later confirmed claim can use raw_receipt_sha256=F.

Choose the intended boundary explicitly before qualification. If failure records denote original scientific operations, bind their invocation identity as well as receipt and reserve both globally; a NOT_STARTED/NOT_RUN_BLOCKED closure should reference the earlier failure as a cause without pretending to be a new scientific operation. If original failure-operation uniqueness is exclusively delegated to the already separate raw/A2/cost checker, narrow the document and summary property to the confirmed projected claims that this module actually checks. Do not describe the current schema as independently checking all failed/unknown operation identities.

## Other reviewed properties

The retained full Head equality, candidate fixed-Q/K equality, generation order, strict numeric gate, actual confirmed next-use requirement, frozen-arm restrictions and same-unit unresolved blocking are consistent with the declared normalized-input boundary. E release requires all 112 generation closures across all 56 fixed units, occurs once, and prevents further selections. Each E slot must use the corresponding retained head and distinct confirmed operation identities; rejected candidates cannot be selected merely because their JSON is available. complete_seed_chain_gains keeps the original eight-seed denominator and returns no complete means when any triple is missing.

The module properly does not claim raw provenance or cost verification. FrozenSet is a public dataclass, so its constructor alone is not an opaque validated capability; actual evaluation repeats the inherited exact_metrics shape/domain checks. Keep normalized/factory-validated inputs as an explicit premise for pre-E structure assertions. The code does not prove physical chronology across hosts or prevent a caller from inventing input digests; these remain the stated upstream boundaries.

## Exact read identities

- chain_records.py: 6840 bytes; SHA256 19963ef259f69c923ed4c6cc4527092b624e0d31b7e64eedfb1dd7bf4ed6c9c8
- chain_ledger.py: 12441 bytes; SHA256 e0236f325bdb2be8d14261de3fa6cce57b71c5748fe1ce08283e4444a37995e6
- CHAIN_CONTRACT_V1_ZH.md: 4243 bytes; SHA256 5b7140d4ed745bf65cbe0a6ce2e5ec46ece670ea979c40af8cfd47ab7a11a77a
- exact_metrics.py: 8094 bytes; SHA256 9fc9329c5ea93da762056f4449731c2516bfb1ec041bd40a7715bdc099354441
