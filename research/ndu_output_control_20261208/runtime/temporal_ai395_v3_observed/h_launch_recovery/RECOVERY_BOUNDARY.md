# Original launch recovery boundary

The original temporal r19 provider identity is
`1a256a6aa9a-e37d-1d439`, stable key
`ndu-ai395-v3-88bf-group-r19-u000-024-v1`, full request digest
`72da2693195a0fceefd7c0b982060a986744b066d8e5a66788d58f7af7b2c582`.
Its original h receipt already reported launch_unknown. A once-only exact
request reconciliation returned the same ID and digest, reused=true,
retried_launch=false and launch=null. It did not resubmit scientific work.

The authorized official `process_retire_unobserved` then produced immutable
fence SHA256
`293d673d4fdc38dca9415f7d936d21f14af09a4037e8211a79a21365056bd4fb`.
It confirmed a future original launch fence and preserved historical outcome
UNKNOWN. The fence explicitly did not itself prove current process
quiescence. Separate fresh system/user service observations found the exact
original named unit not found, inactive/dead and MainPID=0. Neither this
absence nor the fence proves zero historical scientific effects.

The public hepta-runtime source inspected was commit
`69b34953bc4fd3bedc2170374a993df08c2fad69`, `src/mcp/runtime/jobs.rs`.
Its original START helper holds `launch.lock`, durably writes request/inputs,
and refuses a second launch when the original request or ambiguous workload
artifacts already exist. Its `reconcile_retry_allowed` predicate permits
only an isolated system_jobctl record in pending/launch_failed state; operator
records do not use that relaunch path. The actual ai395 identity is operator,
and its observed once-only reconciliation agrees with observation-only reuse.

The deployed controller has a local successor change and is not identical to
that public source. Its actual release manifest was independently read from
the known immutable release directory on the configured Mac host. It is
59,857 bytes, SHA256
`bf6cfcc683f242345a09d3db0637fa064a4c7786e449ba582457273b04170a2c`,
and is retained byte-for-byte as `ACTUAL_RELEASE_MANIFEST.json`.

The manifest identifies operation
`pft-launch-retirement-20261202-f581-v3`, base commit
`09464736e815940ee4c5bf91d36f6c84a3faee2c`, an explicit
original_request_replay_allowed=false and historical_unknown_preserved=true.
Its deployed source bindings include jobs.rs SHA256
`5c985d6ee680f128c0d3fcca738bb0c3d60999e2c64bd28e6156ad43de3db57d`
and launch_retirement.py SHA256
`eaabdc3065ec4650625ff375bbcf9683d16357a42a40f257109d60f3bfe031ef`.
This is exact disk-manifest evidence and actual tool-behavior evidence. It is
not a claim that the public jobs.rs is the complete deployed source, nor a
hash proof of every in-memory controller page.

No service, policy, authentication, SDK, route, installed release, or binary
was modified. There is no currently demonstrated official replay path for
the fenced original operator identity. The missing original chunk remains
in the 40-chunk denominator and continues to block the original full-study
registry and TEST gate.
