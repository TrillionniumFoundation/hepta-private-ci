# Actual single-stat S1 live and cold qualification

The same single-stat retained-file scan measured on Colab has now passed the original live settlement and separate cold-process qualification under the new 26-member source manifest. Only `runtime_measure.py` changed from the earlier S1 bundle; the other 25 members and all four fixed qualification cases retain their exact source bytes.

| Observation | Live process | Cold process |
| --- | --- | --- |
| HeptaRuntime job | `1a2ac3c5cab-d253-24855` | `1a2ac3dfdb5-d253-2488b` |
| Result | `METADATA_SETTLEMENT_QUALIFIED_ONLY` | `COLD_COST_VERIFIED_ONLY` |
| Observed wall time | 0.114823565 s | 0.048417623 s |
| Observed complete-tree CPU | 0.096115000 s | 0.045052000 s |
| Cgroup memory peak | 37,076,992 bytes | 36,462,592 bytes |
| Original exit | 0, complete and durable | 0, complete and durable |

The cold GO was created only after the actual new hot result and its original outer exit/witness had been checked. It binds the 8,586-byte hot result at SHA256 `f606e52a8e3b5fa4233200cbf3f50d4a8847431fc9b9a86c97d87338cbd221f6`; no old hot result or live owner was substituted.

## Actual cases

1. The ordinary metadata callback completed and settled a real COST record.
2. The deliberately failing callback retained a real FAILED record and its original error.
3. An obstructed COST path retained pending/inflight work; the separate cold process refused the missing original and did not infer zero cost.
4. A real COST write, fsync and readback preceded an explicitly injected commit interruption. Cold verification checked that retained original without granting live-resume authority.

For all three existing COST records, the cold projection matched the full reference audit in every checked field and refused omission of an original row. The exact hot case document, hot/cold results, root GO documents and original outer terminals are included.

## Scope

This qualifies `session_runtime` and `phase_finalize` for the changed source manifest and qualifies metadata-only cold replay. It does not establish arbitrary concurrent filesystem mutation, an actual unknown-child-PID case, power-loss directory durability, live runtime resume, scientific driver completion, or model improvement. Physical write bytes remain unknown. Startup and final-write/exit cost remain outside the internal samples and require the separate outer records.

The [Colab paired measurement](../retained_scan_pair_v1/README.md) observed 33.06% less cumulative scan wall time for the fixed stable-tree roster. The algorithm still walks the whole retained tree, so repeated scans of a growing tree remain quadratic in the number of retained files. Closing that remaining budget blocker requires a sound ownership/closure mechanism for incremental accounting; this qualification does not turn an unchecked cache into an exact retained-byte count.
