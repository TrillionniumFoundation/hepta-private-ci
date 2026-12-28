# Process-suite logical-byte readback correction

The first registered suite from `7ffa72b513ad05dc38b872f08d0aab4eba1fbf08`
failed after its main child passed. Evidence commit
`f8e0f73a71cf2e81959055098edefb51d09817d4` preserves that original terminal
state, all 512 actual native returns, 256 independent host integer checks,
128 atomic publications, and three unattempted fault probes.

## Narrow correction

`semantic_storage.read_trace` returns the complete logical object and the
original control-file bytes. For bounded shards, the latter are the index.
The suite inspector now derives canonical logical bytes with
`encoded(logical)`. It compares those bytes to the main child's recorded
logical digest and separately retains the index byte count and digest.
The numerical functions, schedule, state ordering, worker, owner, protocol,
budgets, and overlap gate are unchanged.

This fixes the inspector; it does not rewrite the original failed suite.
The first main remains attributed to its original source.

## Actual-data controls

`test_process_suite_readback.py` consumes the immutable 9,046,140-byte Linux
first-run archive, SHA256
`80d0ac9b72d037727f2d6e2d994dc60a2f9d52d5cbbea59fad2e4f064e55bcaf`.
It validates all 102 member bindings and copies the original main's report
and six semantic files, retaining their bytes. Only the copy's local path is
rebased. The three controls are:

1. Execute the original archived inspector against the actual main copy:
   expect the original digest-gate refusal.
2. Execute the corrected inspector against the same actual bytes: read all
   388 semantic entries and retain separate logical/index sizes and hashes.
3. Change one terminal state word in a separate data-only copy, publish
   internally valid new shards, and retain the original qualification:
   require rejection of the altered complete logical value.

No new native, Cell, exponential, or worker-process call is allowed in
these controls; guarded entry points fail if attempted. Reading the old
512-return records is not new model work. The corrected readback result is
posthoc artifact validation, not another main experiment.

## Remaining probes

The missing, duplicate, and timeout probes remain unattempted at this
source correction. A separate prospective continuation must bind the
original source/evidence and permit only those three probes, at two native
scalar returns per probe. It must stop at its first unexpected failure and
leave the original suite failure unchanged. No main/reference/Picard rerun
is authorized by this correction.
