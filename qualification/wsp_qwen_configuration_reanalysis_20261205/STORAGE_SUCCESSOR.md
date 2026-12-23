# Storage successor; no scientific execution

The initial draft PR 8032 commit `1381b66a5d9d210f87e809f7aedb1a01574728fe` failed the repository's existing 512,000-byte changed-blob policy. Job `145501355489` in workflow run `47465563745` reported the 996,746-byte `evidence/PUBLIC_EVIDENCE_V1.zip` as blocked and exited 1. `storage_history/` preserves the actual job identity and complete checker-step output. The original commit remains in branch history.

This successor replaces that transport archive with ordinary individual evidence files and five naturally defined experiment-condition ledgers. Each ledger contains exactly the original 2,000 records for one condition. Their order, JSON bytes, grading times, answers' source hashes, failures and labels are unchanged. This is a semantic decomposition of the five-condition experiment, not arbitrary byte-sized pieces. No policy, allowlist or scientific acceptance threshold is changed.

`evidence/STORAGE_MAP.json` maps the storage files to all 45 original scientific/provenance files, preserving the original manifest SHA `d6d88a3d75b1b65db3fbd56adf676616be4e769b067e19d253affc4ed0651b7d`. Standard-library reconstruction verifies every original byte. The 10,000-record ledger remains SHA `653e29d7f55453c38d38988585999d65553b9292750029a945c50752795ca803`.

ZIP metadata and original compression levels are also recorded. On the recorded zlib implementation, reconstruction reproduces the historical 996,746-byte ZIP exactly, SHA `013956ef6e03fad3e60c6fb6f2999c9c9cc99f36f14d05daf7ce5254af16d793`. Another compressor implementation can change transport bytes without changing scientific members; the verifier reports transport equality separately. The primary scientific identity is the complete original member manifest.

Run `python verify_bundle.py` for read-only verification, or `python reconstruct_evidence.py --output /new/empty/path` to write a reconstructed evidence tree. No grading, optimization, model execution, new samples or statistical recomputation occurs during this storage repair. Repository-wide CI results are separate from this evidence-integrity check.
