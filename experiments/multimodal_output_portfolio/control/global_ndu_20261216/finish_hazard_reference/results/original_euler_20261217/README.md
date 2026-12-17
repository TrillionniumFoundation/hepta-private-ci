# Original MUNI Euler engineering result and byte preservation

The unique original GitHub Actions run **50100629981**, attempt **1**, job
**154470980090**, completed successfully at source commit
`ccb16d202710bc5c0472ba4ca3afd6782049a9f6`. Its original artifact is
`ndu-muni-euler-50100629981-1`, artifact ID **17140596911**.

## Exact original archive

- Original ZIP: **206,543 bytes**, SHA256
  `cbfa2fd58df16ea93abff7a68022f37e1d76f580655ed97e6ea4b7f5be0faad8`.
- ZIP Git blob: `292d8c351b848405a19b89e3b1f7e0d38b995db4`.
- All **55** original file members and **18** source pins were verified, including
  the hidden `.github/workflows/ndu-muni-euler-engineering.yml`.
- Every original byte, including the complete **2,268,431-byte** `result.json`,
  is preserved in that original ZIP. The full result SHA256 is
  `99fc7aadfcd03ff485e3acacccb41ae67d8482b87cc7c185954ed2e912915c63`.
  A computed Git object ID does not imply a separately uploaded raw result.
- `complete_preservation.json` maps all members, original source pins,
  separately uploaded small files, full job log, resource receipts and paths.
- `github_original_observations.json` retains a fresh read-only original run,
  job and artifact metadata observation. No rerun or repeated artifact download
  was needed to reconstruct this final handoff.

## Actual original result

All five frozen groups passed: paid field, bank and online execution, fixed
baselines, retained failures, and domain rejections. The actual result records
4 paid profiles, 10 paid-field cases, 7 budget profiles, all 15 online
terminals, 5 nondegenerate forced paths, fixed 1/7/25-step baselines,
8 retained failure/boundary records, 15 rejections and 202 adapter-side affine
probe dispatches. The 202 count excludes separate upstream reference calls.
There were zero natural model calls and no training.

The maximum reported affine absolute error was
`1.4901161193847656e-8`, below the frozen `2e-6` bound.
The original gate used Python 3.12.16, NumPy 2.4.6 and Torch 2.14.1+cpu.
Its wall time was 2.4974326539999936 seconds, CPU user plus system time
2.313665 seconds, and maximum RSS 343,777,280 bytes. Its observed limits were
one CPU, nice 15, 4 GiB address space, CPU 90/100 seconds and wall 120 seconds.
There was no timeout and its owned process group was absent at completion.
All eleven fixed wheel identities and the 26.692938274-second installation
phase were checked.

## Actual formatting scope

The actual commands `just --version`,
`just fmt --base b99de85284d9418af4c71a46c7bc0e14bdbfc6f1` and
`git diff --exit-code` succeeded. The original stdout is:

```text
just 1.51.0
No changed files need formatting. Use --all for a full repository check.
```

This evidence establishes the actual repository gate result. It does not
claim that Ruff formatted the experiment Python files.

## Exactly one artifact-only reader

The reader and supervisor were frozen in commit
`f1be602c88e2717128ea49b970d07366b9f40649` before the authorized read.
Its original completed output directory is `read_01`; no second read gate
was run during metadata recovery.

- Full byte review: `d663f25991c5660703ee35a152db9da71b0cfb06`.
- Raw bounded-reader receipt: `6ea0c22f8d1a95832688f164cc13a4d99681bdf8`.
- Full original decoded job log: `d0bf587bb0cd903c1c1011a33a3a9579c1369189`.

The one reader exited 0 after 0.32530993499676697 seconds, CPU
0.30018299999999997 seconds and maximum RSS 25,148 KiB. It observed one CPU,
nice 15, 256 MiB address space, CPU 5/6 seconds, optimize 0 and isolated mode.
Its complete phase cap was 10 seconds with at most 2 cleanup-only seconds.
The same ZIP and reader hashes held before and after execution.

The reader imported neither Torch nor NumPy and executed no archived source.
It checked ZIP integrity, exact membership, source identities, run identity,
install and resource receipts, and the saved JSON predicates copied from the
frozen original supervisor. It is not a second independent numerical probe
implementation and does not demonstrate natural-media quality.

The retained local root is
`/tmp/hepta-euler-artifact-read-50100629981-v1`.
`archived_ci/` holds all 55 original members, and
`read_01/review/independent_review.json` holds the successful read.
The earlier workspace ENOSPC staging failure is preserved in the published
preparation evidence; it did not execute the reader or the original gate.
