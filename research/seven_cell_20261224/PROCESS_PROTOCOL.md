# Independent-process CJ04 read and delayed credit

Run on the isolated Worker and Agentd sources of
0709c7d3d80f1ee1a3a0216b5b5fc2c7a2650089 with the research adapters
`mem_credit_native/owner.rs` and `ports.rs`. Freeze the compiled executable,
three library identities, bridge, inputs and protocol in the local run manifest
before the first native dispatch. No reuse or alteration of a previous journal.

On one machine boot use the same physical owner files, original witness stores
and the fixed quarter profile. The two authenticated test publications have
biases 0 and Q, Q = 2^24. Outcomes for first and latest are Q/4 and 0.
Separate processes write A, write B, read both, repeat both reads within
their window, then settle B and A in reverse order after the read window
has expired. Use a new settlement window per outcome. Reject duplicate
reads after their old deadline. Verify both accepted prefixes and the
complete candidate heads against the stored original parameter materials
after reopening without a transport. Verify conflicts and unreleased origins
without applying any model updates. The positive run has exactly 21 original
calls, including two quarter, six trace and thirteen MEM. No readback,
duplicate or historical inspection may add native calls.

Run one other fresh owner for incomplete-return recovery. After its first
two publications, let a test bridge retain the first READ's original BEGIN
and stop before replying. Reopen at least twice with unusable dispatch paths.
The owner must preserve uncertainty, with no retry and no fresh authority.
Distinguish the experimenter's knowledge of the cut location from the
owner's lower and upper bounds. Do not synthesize a missing response.

Report the full default gates of affected packages for this new staged
checkout and explicitly separate ignored upstream tests. A failed run
remains failed. Do not continue an ambiguous partially completed native
run as if it were fresh. This is same-boot, fixture-authority, local
persistence evidence only. No official V4 data or E, adoption, external
effect or training claims.
