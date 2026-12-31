# Finite evidence and remaining qualification

## Completed R0 protocol

The sole R0 run returned exit 0. The supervisor reported 1.576548322 seconds; this is the bounded software protocol's elapsed value, not network latency or a production service rate.

The actual closure contains 353 files/3,706,696 bytes. All 27 guarded inputs remained unchanged. Nine groups produced 206 successful finite assertions. Full logs have 1,721 events and matching JSON/JSONL snapshots.

| Operation | Attempts | Returns |
|---|---:|---:|
| Publisher |13|3|
| Reader construction |30|17|
| Selected slice |33|21|
| Full materialization |9|4|
| Frozen Stem deserialization |2|2|

Deliberately rejected cases remain in the evidence. Each original model had 19 F32 arrays, 2 F64 arrays and uint8 metadata. Supported representation and exact archive bytes survived reconstruction. Deserialization is not inference or task-quality validation.

There were 0 Stem.step, solver, Owner, network or scientific subprocess calls. The 634 software-provider fetches/596,914 returned bytes include controlled failures; do not divide them by total runtime and call the result network TPS.

Independent post-run stdlib reconciliation performed 1,303 mechanical predicates without importing the candidate, numerical reference or model. It checked the complete output/input identities, original event snapshots, 21 returned byte slices and 4 full archives. These are not additional scientific tests.

Full originals: 418-member private archive, 1,684,495 bytes, SHA256 769d0230511ccbc651f8758621bc5e995da54389c7c8678c5137d50e2b9e42a1. Model parameters and host controls are absent from this public projection.

## R1: completed comparison and independent saved-output reconciliation

The original supervisor reports exit 0. Its clock before writing the runner receipt was 2.442710643 seconds; the POST_FINAL clock before writing that final record was 2.471848702 seconds. Neither is end-to-end transport latency. Six fixed groups completed 1,400 assertions: 36 constructions, 1,272 read attempts, 1,258 returns, 14 expected rejections, 62 statistics calls and 36 closes. The dictionary provider recorded 34,974 calls and 279,740 returned bytes. There were no model, NumPy, Owner, network, child-process or new-thread calls. These are software protocol counts.

The complete inventory contains 25 outputs totaling 27,478,343 bytes. Ten complete small originals were directly exported and rehashed. All 35 source/output originals were subsequently read and reconciled in place; larger originals are retained in the complete archive rather than this minimal public projection. This projection includes exact SUMMARY, metadata-count and raw-timing originals. A separate archive-only operation has now preserved all 25 outputs and 10 deployed source/control files: 35 members, 9,538,801 bytes, SHA256 9b99ec1df5d32a2f88b60e48f2a13ac372ff561430a986e4821db0f97e410e7f. It fully checked each decompressed member and original before/after identities, without calling science. This archive remains at the original authorized host; The complete archive has now been restored byte-exactly and saved in Library. Its private Library identifier is not published. A separate independent audit then completed 181,435 mechanical consistency checks over 70 full file reads, all 2,837 events, 34,974 provider records, 1,258 returned values and nine timing pairs. It imported or called neither candidate nor oracle and created zero new scientific cases. These checks are saved-record consistency and byte-conservation evidence, not 181,435 new experiment samples. See INDEPENDENT_AUDIT_INDEX.json.

### Metadata selection

For each m in {16, 1024, 16384}, original traced visits were:

| Query | R0 entries | R1 entries | R1 bisect calls |
|---|---:|---:|---:|
| Head | m | 2 | 1 |
| Middle | m | 4 | 1 |
| Tail | m | 1 | 1 |
| Empty | m | 0 | 0 |

All 24 observations are retained in evidence/r1/ACTUAL_METADATA_ENTRY_COUNTS.json. The extra non-tail entry is the terminating sentinel. Internal bisect comparisons were not measured.

### All nine timing pairs

These author fixtures use eight-byte chunks to isolate metadata-selection cost; this is not a production chunk-size recommendation. Their complete NPZ sizes are only 1,009, 17,139 and 262,900 bytes. Both R0 and R1 sources run within the same new comparison profile, so its paired measurements must not be compared with the different original R0 qualification's total elapsed time.

Each batch is 64 tail reads after one warming read, using cached bodies. External hashing precedes constructor timing; independent validation and logging are outside the timed batch. Reader-internal bookkeeping remains timed. Constructor work and warm reads are separate observations. All pairs were fixed before execution; there was no speedup acceptance threshold.

| m | Pair | Order | R0 construct ms | R1 construct ms | R0 64 reads ms | R1 64 reads ms |
|---:|---:|---|---:|---:|---:|---:|
| 16 | 1 | R0 → R1 | 0.279150 | 0.236000 | 0.230540 | 0.199612 |
| 16 | 2 | R1 → R0 | 0.234627 | 0.231331 | 0.248754 | 0.198490 |
| 16 | 3 | R0 → R1 | 0.259293 | 0.220882 | 0.227825 | 0.203469 |
| 1024 | 1 | R1 → R0 | 4.574196 | 3.771068 | 2.717866 | 0.216223 |
| 1024 | 2 | R0 → R1 | 4.035241 | 8.744468 | 2.689903 | 0.228897 |
| 1024 | 3 | R1 → R0 | 3.927570 | 3.806214 | 3.114876 | 0.215050 |
| 16384 | 1 | R0 → R1 | 56.703165 | 86.970389 | 43.191822 | 0.363077 |
| 16384 | 2 | R1 → R0 | 82.040159 | 100.217069 | 76.164719 | 0.359701 |
| 16384 | 3 | R0 → R1 | 81.836581 | 74.149714 | 75.704170 | 0.245037 |

At m=16384, the three observed cached-batch ratios R0/R1 range from 118.96 to 308.95. Construction is not free: R1 is slower in m=1024 pair 2 and m=16384 pairs 1 and 2. The m=16384 construction median rises from 81.836581 ms to 86.970389 ms (6.27%). All raw pairs remain in evidence/r1/RAW_PAIRED_TIMINGS.json. Three paired blocks per size do not establish a distribution, confidence interval, sustained rate or production latency.

### Conditional end-to-end cost model

For the same serial workload, let baseline per-request time be T0 = To + Ts. Ts is metadata selection; To is unchanged work, including the baseline construction share. If selection accelerates by s, and the additional construction difference ΔC is amortized across q requests, then:

T1 = To + Ts/s + ΔC/q

T0/T1 = 1 / [1 - f + f/s + ΔC/(q*T0)], where f = Ts/T0.

This identity assumes fixed other work, the same request/cache/provider behavior and a serial cost decomposition. Neither f nor q has been measured in a real Hepta end-to-end service. The cached-tail ratios above cannot be substituted for overall throughput. In a parallel pipeline, an unchanged slowest stage can continue to limit the service rate. This paragraph is cost analysis, not a new experiment.

### Equivalence and remaining limits

The source argument requires identical initial cache state and the same ordered provider return-or-exception stream. Time-dependent providers need not produce the same stream at different call times. Positive continuous extents justify the indexed start and unchanged selected order; see INDEX_CORRECTNESS.md.

Index tuples/mapping retain extra metadata references. Shallow object-size observations do not measure complete RSS increase; the body-byte cache cap is not a process-memory cap. Construction and publishing still visit the complete manifest/archive. Full materialization was not called by the R1 comparison; its unchanged source retains the R0 finite evidence only.

## Still open

Ordinary Owner integration, authenticated publication/adoption, compatibility outside the fixed inputs, distributed availability, real-network retrieval, competing-model scheduling/eviction, unrestricted large-model streaming and production consensus/throughput are not established. Original negative controls, non-improving construction samples and the finite input/profile limits remain explicit.
