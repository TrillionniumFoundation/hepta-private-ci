# Ordered root acceptance: memory/runtime/provider 45-file delta

Fixed baseline: `85f378d4738b655294ff3b31647a2817ba87232c`. Accepted canonical filtered coverage advances from **1908/3898 to 1953/3898**, with **1945** rows remaining. This is neither the whole 25,571-path repository nor moving-main completion.

The three exact ordered removals are 1990→1972 (memory runtime18), 1972→1954 (memory extension18), and 1954→1945 (provider/Bedrock9). Together they add 285075 source bytes and 8403 source lines. Every selected file was semantically read by the peer through EOF; root read all per-file findings and independently fetched the complete original Git blob, matched the full bytes/SHA/size, checked continuous line ranges, and verified exact ordered set subtraction with unchanged surviving row fields. Supporting/current duplicates add zero credit. No Rust tests or model/provider calls were executed by these audits.

## Findings affecting the research implementation

- Summary-file identity truncation can map distinct parsed ThreadIds to one filename. The separately published `03cb276dbe99791851774d08bfc9733a23dc1bd1` repair includes the full canonical ThreadId and real two-summary helper regression source. Rust execution is still pending.
- Known completed provider usage can be lost from the phase-one aggregate after stage-one JSON parsing fails. Core completion telemetry is retained separately, so this is not evidence that all accounting disappears. The aggregate is not a calibrated physical NDU fee.
- Memory search materializes all match snippets before selecting a count-limited page. A large context can duplicate the same complete file many times. The finding is source-level allocation growth; no production OOM was observed. Preserve ordering and cursor semantics in a future page-retention repair.
- Memory read/prompt output caps follow full-input allocation. Path checks and DB leases have real safeguards but do not by themselves establish whole-process filesystem exclusivity or a hard physical-cost bound.
- Bedrock's real model-manager paths use StaticModelsManager, which narrows the previously found common file-cache issue. First-party scoped authentication is gated in the actual caller; custom providers do not automatically enter that bootstrap path. Authentication review here concerns established library use and routing correctness only.
- Bedrock advertises unsupported provider effect idempotency. Static model metadata is not output-generation, training or adoption evidence.

## Remaining status

The common file-cache cross-owner update problem remains open. A correct repair needs consistent models/ETag snapshots, a full expected-entry conditional TTL update and a mutation protocol shared by every writer; provider/tenant identity is a separate prerequisite. Adding only a version comparison is insufficient.

The five generated Hepta TypeScript evidence-schema paths listed in the memory packet remain in the remaining ledger. The earlier informal claim that no Hepta-named path remained was overbroad and is corrected without granting coverage.

All source-time audit status and failed/truncated provisional displays remain recorded in their original packages. These counts accept completed source review, not operational closure of every finding.
