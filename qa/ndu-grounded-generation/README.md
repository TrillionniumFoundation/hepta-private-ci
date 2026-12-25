# NDU evidence contracts

These are offline checks of supplied evidence. They do not collect datasets,
train models, run agents, or grant execution authority.

## Current source and evidence scope

The cohort checker combines the four reviewed branch heads
`686f8aa484a07073f921ddd30215d2525ae5e0bd`,
`64731a3c5ac78104c7a806113dec162029922c32`,
`a5cf6a39b0946e8b8a6d2751dd92fb2cbc533874`, and
`5ddf05102d074525d45a27dd02a9bfbb4d7bb25e`.
It retains strict JSON parsing, bounded descriptor reads, original historical
SHA-256 roots, global task identity checks, comparison limits, and candidate
JPEG custody. The command line requires a dHash distance threshold of at least
four. Lower thresholds accepted by the library are diagnostic comparisons and
do not satisfy the published cohort admission rule.

The missing legacy collector is not a dependency. The production checker keeps
only its canonical RGB identity encoding. Its ordinary fixture suite retains
the original pure image fingerprint algorithm as an independent compatibility
oracle. JPEG verification needs Pillow and descriptor-relative no-follow
directory support; unavailable support produces a denial.

The capability checker hashes and parses the same bounded byte snapshots.
Report and protocol files are limited to 16 MiB each; the episode journal is
limited to 128 MiB and 100,000 nonempty rows. Aggregate metrics must be finite
and reconcile to the journal. Invalid structure, a nonpositive baseline cost,
or changed original evidence is rejected.

Input and receipt parent directories are trusted local directories. Receipt
publication refuses aliases of named input files and the protected image tree,
then atomically replaces the destination. It does not establish trust in a
hostile shared parent directory.

## Historical scientific conclusions

The original design note is preserved byte for byte in
[history/V2_GATES_20261022.md.txt](history/V2_GATES_20261022.md.txt).
Its dated test counts and dependency descriptions describe that historical
revision, not the current checker.

The original report remains at
[../ndu-v2-readiness/2026-10-22/v1-retrospective-gates.json](../ndu-v2-readiness/2026-10-22/v1-retrospective-gates.json).
It is a retained historical record, not a newly executed scientific receipt.
This consolidation does not rerun or qualify the original experiment.

A consistent v1 ledger or disjoint observable image identities does not prove
causal covariance benefit, independent text and pixel generation, statistical
power, a confirmatory frontier gain, entity independence, pretraining
decontamination, or continuous FBSDE convergence. The scientific gates retain
those open conclusions. Repository CI and native Rust qualification are
separate.

## Ordinary validation

From the repository root, run:

```sh
python3 -m unittest discover -s qa/ndu-grounded-generation -p 'test_*.py' -v
```

The fixtures use local synthetic records and small generated JPEGs. Synthetic
trust-root substitution is confined to unit tests; the production historical
SHA-256 constants are unchanged.

## Explicit Source16d research checkers

The Current default entry points remain `capability_gate.py` and
`cohort_firewall.py`, with the existing bounded evidence reads, journal row
limit, input checks, and fixed historical pins.

The imported Source16d experiment and audit modules use the explicit
`capability_gate_source16d_v1.py` and `cohort_firewall_source16d_v1.py`
entry points. They retain the original 128 MiB capability-evidence boundary
and the requirement that a historical exclusion wrapper include its original
integer `image_id`. These are separate input contracts. Source callers and
tests name these modules directly; the default checkers do not fall back to
them. The Source16d reference is in [SOURCE16D_V1.md](SOURCE16D_V1.md); its
updated checker commands and original unresolved scientific gates are in
[V2_GATES.md](V2_GATES.md).

Both original test collections remain executable in the complete unit suite:

```bash
python -m unittest discover -s qa/ndu-grounded-generation -p 'test_*.py' -v
```

The Source16d checker test files end in `_source16d_v1.py`. Their original
fixtures and assertions use the corresponding explicit module and CLI paths.
The legacy collector remains outside the Current default checkers' dependency
closure. Unit results do not establish the still-open scientific gates or
execute historical data acquisition and model experiments.
