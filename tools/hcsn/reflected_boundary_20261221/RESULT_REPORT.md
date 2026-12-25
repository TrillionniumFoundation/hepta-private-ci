# Reflected upper boundary: numerical qualification result

Date: 2026-12-21. Scope: the new, untrained reflected-law profile in this directory.

The second frozen execution passed all 1,422 registered checks. A separate audit of the saved artifacts performed 27,834 consistency checks with no discrepancy. This establishes the tested scalar fields, the 40-active/8-refractory discrete transition law, its constant-boundary stationary behavior, and the recorded moving-boundary qualification. It does not establish a trained network's accuracy, a full-network gradient, or a training-time advantage.

The first execution failed at compilation. Its complete available artifact remains in [FAILED_BUILD.zip](FAILED_BUILD.zip). The only correction was one escaped closing brace in the optional phase-output format string. Comparing the two archived sources confirms that numerical code, parameters, protocols, tolerances, and oracle code were unchanged. No native command, oracle solve, or training update ran in that failed attempt.

## Frozen evidence

The successful result archive contains 52 files and has SHA-256 486d98bbe201bde852eed52388190f3ada192add8aa5d7e8bf4d422adb67273c, size 239,590 bytes. Its input archive has SHA-256 5d3f42c3a7b8b7d8eede7f7c316b960a30678d33dc4858c7eef0773369cefa94. The source snapshot records commit c3a76689d182b2493959d56ddd082ed3449f7652, with per-file identities retained in [SAVED_RESULTS_AUDIT.json](SAVED_RESULTS_AUDIT.json). The compiled native binary has SHA-256 0a79ddd43f0652e19dcb9a564a86dab0b6f4a303e4fb636b78f063801d82fb57.

The old kernel remains byte-identical at SHA-256 dd67a32894130ac8ea3eac4e6252ba662015fcd0bce209b972b763ed056fed28. The new wrapper requires zero inherited escape, returns only the current step's upper loss to the top active cell, and preserves the lower event and refractory FIFO. This is a new reflected law with an explicit compatibility check. The failed nonzero-escape input was rejected before any law update, with state unchanged.

The mathematical scope and deterministic-versus-adapted boundary distinction are in [REFLECTING_UPPER_PROFILE.md](../../../research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md). [PROTOCOL.json](PROTOCOL.json) and [ORACLE_PROTOCOL.json](ORACLE_PROTOCOL.json) define the numerical cases and predeclared tolerances.

## Field and transition results

The field table covers five boundary values and eleven distances, including zero, 1e-12, 1e-8, and the reflecting endpoint. The largest absolute discrepancy over the 18 tested field quantities was 3.552713678800501e-15. The largest of the 40 near-boundary relative discrepancies was 3.3306690738754696e-16, below the registered 3e-10 tolerance. These comparisons use the saved independent high-precision references; the audit did not reevaluate that oracle.

The audit recomputed the differential-equation residuals directly from saved field values. Maximum residuals were 6.94e-17 for Call, 7.98e-17 for the discounted hitting function, and 1.81e-16 for the risk-shape equation. Lower value/slope conditions and upper derivative conditions matched the registered endpoints. These are scalar frozen-boundary field checks; they are not a claim that a time-dependent optimal stopping problem has been solved.

All three saved 48-by-48 transition matrices were reconstructed entry by entry from the declared rates, saved reset weights, lower-event insertion, and FIFO shift. Every one of the 6,912 entries matched; all column sums were exactly one in the recorded binary64 arithmetic, and the minimum entry was zero. Multiplying each matrix by its saved stationary law gave maximum residual 1.3877787807814457e-17.

Each upper-edge case started with unit mass at active index 39. After one step, index 38 held 0.21875 and index 39 held 0.78125; returned upper mass was exactly 0.3125, the lower-event amount was zero, and escape remained zero. This directly checks the upper reflection convention, including the probability retained in the top cell.

## Constant boundaries and continuum refinement

Each native constant-boundary run used 4,096 steps. Its final active and age distributions matched the corresponding independent finite-grid stationary solution. The largest active-distribution discrepancy was 1.3322676295501878e-15; the largest stationary tail-rate discrepancy was 1.3877787807814457e-14. The largest recorded path mass error across these three runs was 1.7319479184152442e-14. Escape remained zero.

| Boundary | Native tail rate after 4,096 steps | 40-cell stationary rate | 1,280-cell oracle rate | Continuous stationary rate |
| --- | ---: | ---: | ---: | ---: |
| -0.45 | 0.7042253521200849 | 0.7042253521200987 | 0.7142757495277837 | 0.7142857143122530 |
| -0.25 | 0.9803921568632382 | 0.9803921568632307 | 0.9999804691335945 | 1.0000000000021187 |
| -0.05 | 1.6129032258064895 | 1.6129032258064961 | 1.6666124149607007 | 1.6666666666669023 |

The difference between the 40-cell and continuous columns is real discretization error. In the separately recorded oracle refinement, the active grid grew from 40 to 1,280 cells while time step and FIFO resolution changed according to the registered schedule. The finest mean-first-passage-time error was about 1.953125e-5 in all three cases, compared with about 0.02 at the coarsest grid. For mean hitting time, event rate, their declared boundary derivative, discounted reset hitting value, and its boundary derivative, the final refinement ratios ranged from 3.9994141584 to 4.0000000047. This is numerical evidence of second-order behavior for these fixed-boundary observables, not a new proof or native qualification at every finer grid.

Cell-integrated stationary active-density L1 errors decreased from 0.02119 to 2.3616e-5, 0.02545 to 2.9081e-5, and 0.02991 to 3.7108e-5 for the three respective boundaries. The audit recalculated these differences from the saved stationary arrays and elementary integration of the stated continuous density. It also verified the saved occupation vectors against the forward-generator residual without solving another system.

## Prescribed moving boundary

The separate native moving-boundary case completed 4,096 steps and crossed 96 reset-spline intervals. Its maximum recorded speed was 0.14725845942865634; maximum recorded path mass error was 7.538414337204813e-14. Escape and cell disagreement remained zero. The saved expected lower-event count was 52.19484632639862; the last 1,024 steps gave rate 1.0251865228001382.

The original qualification recorded maximum native-versus-independent final errors of 6.938893903907228e-17 for active mass and 1.3877787807814457e-17 for age mass, with total event-count difference zero. The audit verified the saved gates, final mass, counter totals, and tail-rate arithmetic. The independent moving reference's final vector and full trajectory were not retained, so this audit cannot independently reconstruct those comparison errors without repeating the reference integration. No such integration was performed. This moving rate is a transient result for the prescribed path, not a fixed-boundary stationary rate.

## Complete recorded work and costs

There were 12 native commands: fields, escape rejection, three constant runs, three upper-edge runs, three matrix runs, and one moving run. Successful native law calls total 16,531, corresponding to 132,248 cell updates because each law call updates eight identical cells. This count contains no task-model forward or training update. The original qualification also performed 54 independent grid linear solves and 4,096 independent moving reference cell steps. The saved-data audit performed none of those scientific operations again.

| Recorded phase | Exit | Wall seconds | CPU seconds |
| --- | ---: | ---: | ---: |
| Attempt 1: compile failure | 1 | 4.855926721 | 2.300974 |
| Attempt 2: compile | 0 | 6.311725806 | 4.294369 |
| Attempt 2: full qualification | 0 | 7.948798153 | 4.095927 |
| Sum of these disjoint phases | — | 19.116450680 | 10.691270 |

The two recorded executor windows, including archive creation, sum to 19.707989897 seconds. Four successful formatting operations outside those windows sum to 10.073331189 seconds. Preparation, source freezing, and transport are not fully timed. The 12 native-command receipts sum to 0.395994298 wall seconds and 0.275396 CPU seconds; these are nested within the successful qualification phase and must not be added to it again. None of these timings is a measured training speedup.

The scalar/reflected-law qualification is passed. Coupled-network gradients, optimization on real fit data, development quality, and broader modality comparisons require their own evidence. See [SAVED_RESULTS_AUDIT.md](SAVED_RESULTS_AUDIT.md) for independent audit scope and limitations.
