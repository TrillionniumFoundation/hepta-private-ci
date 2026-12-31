# Scale-result shape validation

Baseline: `0de78184cdf6892155b0ca6e9b15789409c3c99c`.

The validator formerly checked metric presence but accepted booleans, nonfinite values and negative resource measurements. Non-object roots could raise `AttributeError`. The fix requires JSON object roots, exact integer cell counts, finite numeric metrics, nonnegative resource metrics, and integer RSS/starvation counts. Signed task utility and fractional latency/throughput remain valid. Huge Python integers are supported without conversion to float. Malformed JSON receives a diagnostic and exit status 1.

`before.log` records the new regression cases against the original implementation (75 failed subtests, 5 errors); `after.log` records all 16 tests passing after the fix. The entry point is `python3 -m unittest discover -s qa/meta-network-scale -p test_scale_matrix.py -v`. These tests validate result shape; they do not establish that a measured scale experiment or task benefit exists.
