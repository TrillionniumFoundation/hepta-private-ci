# Batch the observed allocation indicators across the HIA and C interfaces

Reuse the exact indicator pairs and their signed use counts from
[the closed allocation](../direct_flight_closed/README.md).
Reconstruct from the previously paid replay, check the original
256 subset values and the exact eight contributions for every
placement. No new score or deployment. The 16 reassignments and
the original will be reported separately per roster.

One native call should process all unique pairs **in one deployment**.
Transfer the same 16 input bytes and 64 output bytes per pair as
the single-item call. Keep the existing host accumulation and
nonlinear corrections. Compare old HIA v9 and C single calls with
new HIA v9 and C batch loops in the same shared objects per backend.
Keep a direct Python baseline. Time the preparation of terms, the
allocation from terms including host accumulation, and the full
path. Separate compiler and loader, input framing, preframed ABI,
output decoding and a native driver loop without per-call Python
work. Shuffle the method order by rotation and repeat in reverse.
Use one warmup and nine timed samples per method on the actual
term lists. A repeated driver workload may replay the same lists
to reduce timing noise. Report how many times they were reused,
not as independent observations. Include cold build and setup
costs when explaining deployment choices.

Require exact per-item output and status. The batch validates
every pair before writing any result. Permit zero pairs, reject
partial frames, inconsistent output sizes, disallowed masks and
an invalid item appearing after valid ones. Keep the single-call
contract unchanged. Include the complete 6,305-pair corpus,
boundary and length errors, and an exact nonlinear synthetic case
in validation. No timing of a privileged concatenation across
independent users as though it were one online request.
