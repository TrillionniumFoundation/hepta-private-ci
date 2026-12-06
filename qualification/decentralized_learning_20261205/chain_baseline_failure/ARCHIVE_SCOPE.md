# Retained evidence scope

The audit downloaded all three original GitHub Actions artifact archives and
verified their byte lengths and GitHub-provided SHA-256 values. Those archives
total 27,540,881 compressed bytes. Their complete identities and URLs are in
`artifacts.json`; the fixed workflow run is 43729710156, attempt 1.

This directory keeps the complete original run metadata, source identity checks,
three unmodified manifests, child/controller results, bounded scalar excerpts
from the confirmation reports, and the derived findings. It does not duplicate
the large original packet traces or claim the excerpts are the full reports.
The manifests bind the original full-report SHA-256 values before/after validation.

`summarize_baseline_failures.py` is the exact audit script. To repeat its archive
checks, download artifacts 14167774072, 14168246168 and 14170447697 from the fixed
run, and place their unchanged bytes alongside the script as
`artifact-<id>.zip`. It validates each complete archive and the full confirmation
report before deriving the small findings file. Running it does not execute CI,
the archived binaries, or model training.

The diagnosis locates the business-confirmation rejection. It does not identify
the dominant runtime bottleneck or contain a repair for it.

The historical Rust source is retained as `source/public_v3_from_zero.rs.txt`
with unchanged bytes, so formatting tools do not treat evidence from another
repository as a new compilable Rust source file. `SOURCE_SNAPSHOT_NAMES.json`
records that filename mapping and original SHA-256. No Rust implementation in
this research change is compiled or modified.
