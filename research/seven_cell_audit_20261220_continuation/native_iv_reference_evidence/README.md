# IV-W reference qualification and independent evidence

These are byte-identical publication copies of the once-executed fixed host
reference and a separate read-only arithmetic review. Original records remain
unchanged outside the repository. This directory records no actual IV native
execution; that later qualification must be published separately.

The published eight-source reference commit is
`8caf979bc2d2536c48f87a32bf301b384942126c`. Its source and result pins are in
`REFERENCE_SOURCE_MANIFEST.json` and `REFERENCE_RESULT.json`; the complete
actual outer launch is preserved separately from internal process timing.

The independent checker imports only its own `review_math.py`, decodes saved
before/after bytes, and solves physical-unit Fraction moment equations by
Cramer's rule. It never calls the original reference ABI, fixture factory, or
native library. The executed checker bytes are preserved in `checker/` and
indexed by `REVIEW_SOURCE_MANIFEST.json`. Original absolute evidence paths in
receipts intentionally remain unchanged; they are provenance, not portable
execution assumptions.

The 58 frames contain 18 candidates, 6 HOLDs, and 34 rejects. All 3,091 valid
rows, 240-byte outputs, 44 ratio/box checks, and declared work counts match.
The denominator reaches 134 bits and numerator 142 bits. The offline review
adds only 3,091 Fraction row calculations and its separately recorded CPU/wall
cost; it adds no native calls, frames, or statistical samples.

Read `REVIEW_ZH.md` for the arithmetic, cost, and interpretation limits. Numeric
qualification does not prove instrument exogeneity, finite-sample performance,
owner adoption, or RSI.

`LIBRARY_INDEX.json` identifies a complete durable archive including original
raw transcript, eight source bytes, snapshots, preparation history, launch
logs, review source/results, and native V2 source-only review. All 93 archive
entries were verified both before upload and after an independent Library
readback. Signed transfer URLs and private materialization credentials are
excluded from this publication.
