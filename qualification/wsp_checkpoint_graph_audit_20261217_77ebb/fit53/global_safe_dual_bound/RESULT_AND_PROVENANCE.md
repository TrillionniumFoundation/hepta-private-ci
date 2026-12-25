# Fixed-B all-safe distance bounds: completed results

Two independent, frozen computations bound the size of a necessary Q147 edit under the fixed selected Belief and fixed rationalized terminal-score model.

| Computation | Lower Q-edit norm | Candidate norm | Squared lower/candidate ratio |
|---|---:|---:|---:|
| Maximum of exact per-group safe-witness union distances | 0.023029648461429724 | 0.10467212644656707 | 0.04840748540532828 |
| Filtered necessary-row dual with exact nonnegative ray scaling | 0.01614853799176962 | 0.10467212644656707 | 0.023801499852614472 |

The second method keeps 32 of the previous 38 nonzero dual rows: 31 singleton-safe rows and one all-fixed-safe row. Six rows depending on a nonmandatory Q witness are removed. The positive strict margin is also removed. The resulting constraints are necessary for the weak closure of the full safe-action union. Reusing the unscaled multipliers gives a negative lower bound; maximizing along their nonnegative ray gives scale approximately 0.007360451142026439 and the positive bound above.

Both bounds remain far below the candidate distance. They do not establish that the selected candidate is near-optimal over all safe witnesses. The first bound is stronger; retain both results rather than selecting only the favorable method. Neither varies Belief or the input layer, proves optimal global NDU, or supplies a guarantee for arbitrary floating-point argmax executions.

## Execution and preservation

The four original source/protocol/review files were published and read back at commit 990e61915b801d19b718d724296d987c9cae2d43 before the filtered-dual computation. The original scan completed once with exit code 0 in 0.704979262 CPU seconds and 0.7233142460027011 wall seconds. It used no Actor calls, new worlds, entropy, or optimizer calls.

The executor reset after the complete tool stdout was received but before the original /tmp outputs were archived. RETAINED_TOOL_RESULT.json explicitly transcribes the retained stdout values; it is not presented as the original SUMMARY.json or private witness bytes. The original private filtered witness was 29,178 bytes with SHA-256 11395a7e494c9bd0a74d74331a86e376395cc53c089765ffbec5db2ae0d26bc1 and is no longer present locally. The committed deterministic source and separately preserved inputs permit its reconstruction.

check_retained_values.py checks the exact retained fractions, primal-dual gap decomposition, positivity, and reported floating summaries. Its successful result is a scalar consistency check, not a reconstruction of the lost row witness and not a rerun of the scan.
