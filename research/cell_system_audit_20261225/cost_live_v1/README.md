# Actual S1 live and cold verification — 2026-12-25

The unchanged S1 cost-prefix implementation now has actual live settlement and independent cold-process verification for `session_runtime` and `phase_finalize`. Both HeptaRuntime jobs exited successfully with complete, durable terminal records. Exact result identities and measured limits are in `ACTUAL_VERIFICATION.json`.

## Execution and result

Four fixed cases exercised real filesystem writes, file fsync/readback, settlement and prefix commit. A normal callback completed; a deliberately failing callback retained FAILED; a deliberately obstructed COST path retained pending/inflight work and refused queries; an explicit interruption after actual COST fsync/readback retained the uncommitted original. No time, CPU, PID, owner or COST witness was fabricated.

The cold job used a new actual process and its own root GO bound to the completed hot result. It checked all three retained COST files, rejected missing and omitted originals, preserved COMPLETE and FAILED, and reconstructed structural replay objects only. Those objects cannot authorize live resume.

| Run | Actual wall sample | Actual tree CPU sample | Result |
|---|---:|---:|---|
| Hot | 0.078202628 s | 0.059051000 s | METADATA_SETTLEMENT_QUALIFIED_ONLY |
| Cold | 0.056205101 s | 0.052321000 s | COLD_COST_VERIFIED_ONLY |

These are the recorded intervals. Startup, final-result writes and process exit are not claimed to be inside the final internal sample; their original external runtime terminals are retained. Physical write bytes remain unknown. File fsync does not establish directory durability after power loss.

## Exact source and reproduction

`SOURCE_MANIFEST.json` pins all 26 Python files. The 23 dependency modules reuse unchanged Git objects; `SOURCE_LINEAGE.json` records their original identities. Only the three qualification modules are new. The bundle embeds no old private study payload.

Use the entry points and runtime-owner contract in `HANDOFF.md`. That document was frozen during static handoff, so its opening “unexecuted” statement describes that earlier checkpoint; this report supersedes only its execution status. A fresh run needs its own actual owner, create-only destinations and newly reviewed GO. Never reuse the old PID, deadline or execution receipt.

## Remaining work

Three consumers, an actual UNKNOWN child-PID boundary, scientific resume, complete study-budget accounting, candidate adoption and RSI remain separate gates. This slice executes no Reader, native model, E release or formal data read and establishes no full-study performance result.

The separate source review found that `record in session.records` dispatches to a phase-ID dictionary lookup and canonical row comparison, rather than traversing the historical prefix. The retained-directory walk is the independent cost examined by the subsequent Colab measurement.

