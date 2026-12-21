# Actual HIA selection on preconditioned policy paths

The single authorized execution completed all **3,240 paths** (three seeds,
three trained arms, 360 observed inputs each) with **5,822 actual native HIA
selector calls**, exit code 0, and no failed path. The source and protocol
were published before execution in commit
`4ee31ec636234fd9bc2d5cb491362e03ca5f490d`. All 12 source hashes remained
unchanged across the run. No targets were read, no policy was trained or
reselected, and no terminal tree was enumerated.

The authoritative report is [profile/report.json](profile/report.json), SHA256
`18c0442165fb0fd93d3ca625bad9ea78cbaf17e50e7147236ab440100fce8873`.
The [execution receipt](execution_receipt.json) retains the exact invocation,
publication commit, before/after source hashes, exit status and log hashes.
Every attempted path is present in one of the nine compressed trace files;
the nine NPZ files retain the generated outputs.

## Three separate results

1. **F32 native selection:** all 5,822 returned native actions matched the
   independently computed feasible F32 numeric argmax. There were zero
   reference disagreements or illegal native actions. This is what the report's
   `passed` field qualifies.
2. **Observed F64 policy behavior:** all 5,822 native actions also matched the
   original F64 probability argmax on the same visited states. Every observed
   F64 top-two score gap exceeded twice its recorded rounding error. The
   smallest gap was `0.015564326596492428`; the largest absolute F32 rounding
   error across the visited feasible scores was `9.408647798636594e-07`.
   These are observations for this frozen execution, not an all-input
   equivalence theorem.
3. **Final outputs:** token, every image pixel, route, forced-stop flag and
   measured MAC count were numerically identical to the corresponding frozen
   F64 export for all 3,240 paths. Every actual layer inventory satisfied
   `sum(layer MACs) == measured_macs == spent <= 18000`; STOP preserved the
   last actual payload. No quality evaluator or evaluation target was used.

## Actual route coverage

| Seed | Arm | STOP | T | I | TI | IT | Native decisions |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1103 | confidence | 231 | 129 | 0 | 0 | 0 | 489 |
| 1103 | state | 0 | 360 | 0 | 0 | 0 | 720 |
| 1103 | blind | 0 | 360 | 0 | 0 | 0 | 720 |
| 2207 | confidence | 186 | 174 | 0 | 0 | 0 | 534 |
| 2207 | state | 21 | 324 | 1 | 14 | 0 | 699 |
| 2207 | blind | 0 | 360 | 0 | 0 | 0 | 720 |
| 3301 | confidence | 220 | 139 | 0 | 1 | 0 | 500 |
| 3301 | state | 0 | 360 | 0 | 0 | 0 | 720 |
| 3301 | blind | 0 | 360 | 0 | 0 | 0 | 720 |
| **Total** | | **658** | **2566** | **1** | **15** | **0** | **5822** |

The native action counts were 3,225 STOP, 2,581 text and 16 image choices.
The 15 TI paths finished after both refiners without a third decision.
There was no observed IT route; this execution does not establish IT coverage.
The real deployment path now exercises content-dependent STOP/T routing and
actual image refinement, beyond the earlier all-T selected-policy run.

## Cost and timing scope

| Route | Paths | Actual neural Linear MACs per path |
|---|---:|---:|
| STOP | 658 | 6,080 |
| T | 2,566 | 9,568 |
| I | 1 | 11,296 |
| TI | 15 | 14,496 |

Each actor evaluation still performs the original 288-MAC F64 affine forward.
The F32 conversion, signed-score adapter, FFI call and control checks add
non-Linear work, retained separately as measured wall-clock intervals in every
native event. `control_bridge_ns` includes `conversion_ns` and
`selector_ffi_ns`; `path_wall_ns` also includes checks and generation. These
overlapping intervals must not be added. The complete subprocess wall interval
was approximately 4.238 seconds, including output serialization and checks;
it is an instrumented observation, not a throughput or speedup benchmark.

Only the action selector executes in the retained HIA ELF. The encoder,
neural actor, text/image heads and refiners remain NumPy F64. This run does
not qualify native HIA neural operators, training acceleration, global
optimality, an estimator of continuation Q, or a model-quality improvement.
It verifies a specific native selection bridge on actual generated paths.
