# Original observability launch: retired, historical execution unknown

The only request was job `1a254f84d60-e37d-1b714`, key
`hepta-complete-state-observability-train-20261208-v1`, exact digest
`091cef6acce79185e42c4b8efb9babeba07ec15b8eaec032a7c263bcafa282ae`.
The original start returned `launch_unknown`; it was never replayed under the
same key or submitted under a different key. Source commit was `41a35f5`.

The first status/read reconciliation could not reach the original host. A later
status found no original runtime job directory. Read-only file and recursive
directory probes found neither the complete workload output directory nor the
original runtime directory. The original wrapper places its source, temporary
work, logs, and final artifacts under those two directories. These observations
are not a proof of no historical execution or zero historical cost.

Using the exact original digest and original launch lock, the dedicated
`process_retire_unobserved` operation published an 821-byte immutable fence,
SHA256 `137867627358316eb6a398dbfe702939106d87f061244d0cfbe444a1b0ed9519`.
Its receipt states:

- `state = retired_unobserved`;
- `future_original_launch_fenced = true`;
- `retirement_publication_confirmed = true`;
- `historical_execution_outcome = unknown`;
- `current_process_quiescence_verified = false`;
- `business_effects_reverted = false`;
- `original_request_must_not_be_replayed = true`.

No numerical result, target observation, future evaluation or zero-step claim
is inferred from this receipt. No replacement computation is part of this
record. Any later controlled experiment requires its own identity and explicit
provenance, and must retain this unknown historical cost. The original prior
clock study's separate `5 observed + 1 UNKNOWN` result is unchanged.

The complete original request is retained for audit only. **Do not replay it.**
