# Retrieval and independent audit completed

| Package | Logical files | Extra export manifest | Archive bytes |
|---|---:|---:|---:|
| original_18_fits | 167 | 1 | 260606 |
| paired_48_fits | 235 | 1 | 592575 |
| quality_panel | 330 | 1 | 17099526 |

All three archives were fully retrieved and checked against their recorded whole-archive and per-file hashes. The independent audits verified the 18-fit study; all 48 paired fits and eight warmups; and all 40 quality candidates, 19 calibrations, 22 native heads and 18 matched-lambda solver pairs. The matched pairs have identical prediction vectors and different logit bits and float32 heads. Validation selection stayed frozen. No new fit or native forward was run for retrieval or independent auditing.

Previous solver-layout failures and the auditor’s separately recorded operational correction remain retained. The measured CPU B/A geometric mean is 1.120046280870 for the fixed readout implementations on one shared host. It is not a full-network or multimodal training speedup, nor an isolated measurement of BP overhead.
