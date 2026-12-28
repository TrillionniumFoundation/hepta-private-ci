# Audit evidence and replay

`REPOSITORY_AUDIT_ZH.md` describes the complete content inventory of main
`1c9bba2f4add855f5f47bde99d340bad3b7ab731` and the narrower semantic review.
The main head was checked again after the new numerical implementation and
remained at that commit. File-count coverage is not a claim that every line
or every historical branch has been proved correct.

The two complete inventories are retained losslessly as
`main_inventory.json.gz` and `main_content_manifest.json.gz`.
`manifest_packages.json` records compressed and uncompressed hashes. They
contain paths and content identities, not repository file contents or secrets.
The original scratch names in the report omit the `.gz` suffix.

The selected historical branch sources remain available at the pinned GitHub
commit links in the audit; they are not copied again into this directory.
`historical_record_recheck.json` verifies stored prediction records, and is
not a rerun of their training. `../historical_cases.json` contains the extracted
old moving-boundary cases and their provenance.

`NUMERICAL_PRIOR_FAILURE_REVIEW.md` and `numerical_prior_review.json` retain
the issues found in the earlier implementation. `EXTREME_DIFFUSION_REPAIR.md`
and `extreme_diffusion_review.json` record the later high-precision repair.
`extreme_diffusion_preformat_ast.json` retains the formatting identity check.
The learning-design review predates the final extreme-diffusion repair and
records the actual versions it checked.

The replay scripts have portable paths and require a fresh output location.
Those I/O changes and formatting do not alter the numerical expressions in
the original independent reviews; the retained result files are unchanged.
From the parent research directory, for example:

```bash
python audit/hx_reference.py --output /tmp/hx-reference-new.json
python audit/review_extreme_diffusion.py --output /tmp/extreme-review-new.json
python audit/scan_main.py --checkout /path/to/pinned-main-checkout --output /tmp/main-scan-new.json
```

The inventory scanner requires the indicated pinned checkout and refuses a
different `HEAD`; it never rewrites that checkout. The high-precision check
requires mpmath in addition to NumPy, SciPy and Torch.

`compute_readiness.json` is a deliberately labeled summary of the fresh
HeptaRuntime readiness probe, with account names omitted. It is not a raw
provider allocation receipt and records no cloud training.
