# Finite CTMC uniformization: fixed 9-positive / 23-rejection actual qualification

**Accepted scope: `ACCEPTED_FIXED_FINITE_9P23R`.** This package preserves one completed Colab scientific execution: 32 candidate calls (9 returns and 23 expected refusals), a sealed candidate stage, and 9 independent K64 block-matrix reference calls. ROOT's final read-only review passed 2,533 checks over the unchanged retained originals. No candidate or reference computation was repeated for publication or independent review.

## What was verified

The candidate uses a fixed uniformization rate and horizon for a finite affine generator path. It saves a transition matrix, its parameter direction, and separate whole-row TV and direction-l1 error bounds. The independent reference uses the original generator and direction in a noncommuting block-matrix Taylor calculation with two distinct analytic tails. Acceptance compares the **upper error envelope** with the candidate bound; interval overlap alone is insufficient.

The nine cases include zero horizon, a zero generator with a nonzero direction, J=0, L=0 with x=4, a noncommuting three-state path, the dense four-state J=32/m=31 boundary, a legal negative direction, a rare rate of 2^-63, and a singleton. The exact saved Fraction values are in `originals/actual/science/`; ROOT's readable table and limitations are in [READOUT_ZH.md](root_actual_review/READOUT_ZH.md). J is an index: J=32 includes at most 33 Poisson terms.

The J=0 and L=0 cases retain intentionally coarse valid bounds. They do not establish uniformly small error. The rare-rate candidate transition and direction remain positive, and the saved reference lower endpoints are positive. The 23 refusal cases retain their original codes and partial-work observations; the deadline case covers a preexpired deadline only.

## Observed work, resources, and retention

| Quantity | Observed value |
| --- | ---: |
| Candidate calls | 32 = 9 returned + 23 refused |
| Candidate logical attempts / completed positive terms | 29,135 / 153 |
| Independent reference calls / logical operations | 9 / 171,212 |
| Call-event records | 82 |
| Frozen scientific source files | 50 |
| Scientific output files / bytes | 66 / 271,539 |
| Actual execution files / bytes | 71 / 313,256 |
| Complete archived originals / bytes | 153 / 1,666,533 |
| Provider submissions / owned releases | 1 / 1 |
| ROOT final read-only checks | 2,533 / 2,533 |

The original scientific process took about 1.8354 seconds; the enclosing transport interval recorded before its final receipt was about 2.7288 seconds. These intervals are nested and are not added. They are observed host durations, not a physical-cost model or a claim about sustained research duration.

The run recorded Python 3.12.3, one CPU affinity, a per-process AS limit of 512 MiB, and complete supervised tree quiescence. Whole-tree aggregate memory was not verified. The scientific, worker, archive, collection, and platform-log quantities remain distinct in the retained manifests and capacity documents.

## Exact package layout

- `originals/`: all 153 unchanged static and actual archive members, including explicit source, frozen RUN, serialized packet, rendered public entry, scientific outputs, and transport receipts.
- `collection/`: the three textual formal collection files. The two original ZIP volumes remain retained in Library; their exact identities and member relationships are in `ARCHIVE_RETENTION_V1.json`.
- `source_preparation_v3/`: unchanged source-preparation records, JSON prerequisite envelope, exact transport patches, and invocation metadata. Duplicates of archive members keep their original path relationships.
- `control/`, `readback_source_v1/`, and `readback_v1/`: public route projection, final RUN gate, the original collection readers, all original reader results, and collector correction history.
- `root_actual_review/`: both independent ROOT reader versions, their full failed/passed reports, the narrow correction, final acceptance, and Chinese readout.
- `PUBLICATION_MANIFEST_V3.json`: exact byte, SHA-256, and Git-blob identities for the public payload.

All stored source files are evidence of the versions actually used. Historical SOURCE_ONLY, pending, V1 filenames, and earlier PASS labels are left unchanged. The later acceptance records state the current qualified scope. Publishing this snapshot does not activate any workflow or rerun its entry point.

## Preserved failure and correction history

V1 reached planning with zero scientific execution. A later V2 transport attempt stopped before creating its scientific child because a `.patch` prerequisite was outside the binding's required JSON filename domain. V3 wrapped that exact 1,910-byte patch in a JSON envelope and retained the strict original predicate. The old failure, source reviews, and later domain correction are kept; across those transport versions, the scientific execution count is one.

ROOT's first read-only review subsequently rejected a global filename check because an explicitly retained historical prerequisite contained “FAILURE”. The second reader changed only that predicate to the current `actual/` directory's `FAILURE.json`. It reused the same 153 originals and completed 2,533 checks. The first failed report and exit 1 remain visible. This was a reader correction, not a scientific rerun.

## Scope still open

This result qualifies the fixed finite CTMC transition-and-direction cases only. It does not establish a natural conditional law, calibration on real observations, complete physical costs, encoder/decoder quality, a critic's quality benefit, native/HIA equivalence, or a training improvement. Virtual Poisson self-loops do not add real output events or NDU decision layers.

Private provider control, session/endpoint records, and raw H status are retained separately and excluded from this public tree. Their omission is recorded by identity, not replaced with synthetic receipts. Unrelated UNKNOWN tasks are not rerun or reclassified by this package.
