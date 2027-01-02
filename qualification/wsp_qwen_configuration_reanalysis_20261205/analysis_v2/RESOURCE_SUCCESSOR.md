# Resource-only successor after the preserved 2 MiB record-cap failure

This is analysis v2 of the same retrospective public-output regrading. Analysis v1 actually graded 617 records, used 1.67666022 CPU seconds (1.7259368309751153 wall seconds), and then failed at its 2 MiB JSONL-record limit. Its source, sealed plan, partial compact scores, empty parser-event log and RESULT remain unchanged. The v1 RESULT SHA-256 is 21a6a288cfeeca12904cf6ab832e337bbb6ed04bb2da859484d97a4af4ee7dae.

A separate, zero-grading, streaming byte diagnostic scanned all five compressed JSONL members. Every member contains exactly 2000 newline-terminated records and matches the author's full uncompressed SHA-256. There are 91 records larger than 2 MiB: 2 base-thinking records and 89 edited-thinking records. The largest record is 3,799,692 bytes. The diagnostic SHA-256 is 8f31018ab18d9dd3584986595919c2e06c6e52e25c69251e1b434395c4f5333e.

The only executable change is to replace both 2 MiB single-record limit expressions with 4 MiB. SOURCE_REPAIR.patch records the complete diff. The total streamed uncompressed cap remains 1.5 GiB; all five members total 795,903,456 bytes. The memory cap remains 768 MiB, the retained disk cap remains 128 MiB, and CPU soft/hard limits remain 350/360 seconds. Internal/outer wall limits remain 390/420 seconds. At least ten CPU seconds remain between the soft-limit exception and hard kill for final input-hash checks and result preservation.

The original author grader, package pins, reference answers, record schema, token caps, answer extraction, timeout behavior, all statistical formulas, problem pairing, bootstrap seed/resample count and comparison rules remain unchanged. Token-cap, schema, identity or parse exceptions are retained as failures; no long record is skipped or assigned an invented grade. This loader correction does not establish in advance that all JSON records pass the unchanged semantic gates.

The successor regrades all 10,000 existing author answers rather than reusing the 617 partial grades. If it completes, total research-answer grading calls across v1/v2 are 10,617, of which 617 are repeat work on identical observations. They are not extra independent samples. Zero new model answers, new edits, training steps or GPU inference are performed. A post-run compact comparison may check the 617 repeated raw-line identities and grade outcomes without further grading. No reported author score is used to tune the grader.

The original REANALYSIS_PLAN.md remains the scientific plan, with its 2 MiB resource statement explicitly superseded only by this resource-only successor. The original published results were already known. This is not a fresh blind benchmark.

