# One actual Encoder batch for a bounded head group

This is a separate `cell-action-head-shared-forward-q24-v1` numerical profile.
The previous single-head profile, canonical binding tuple and call-count
semantics are preserved. Its feature evidence now retains the actual private
batch's immutable Arc instead of allocating another copy; there is no public
constructor for a feature batch and no authority minted from persisted values.

The constructor bounds 32 cold head artifacts, 1 MiB per artifact and 4 MiB in
total before hashing/decoding them. All borrowed specifications are checked
before copying. Every canonical head binding must agree with the actual owner
on feature ABI and generation, with every other member on feature width and
source profile/input width, and have a distinct Cell id. The group digest
commits to the exact execution order, each member's ordered action candidates,
source scope/principal/run, source frontier, projection recipe and the declared
sum-of-products budget. These are consistent host assertions, not authentication
of observations, grants, teacher labels or usefulness.

One execution enters the real owner once and passes its private batch to all
heads. The original group receipt owns that shared cost once. Each member's
receipt references the group request digest and records its own actual head
entry and `d * (a + 2)` product bound. That bound includes value and uncertainty;
an early head failure can execute fewer products. Constructor/validation work,
encoder internals and request replay overhead are not claimed to be free or to
equal this product count. Group elapsed time and member elapsed times are not
additive independent charges. No physical base-forward count is inferred from
the owner-entry count; a concrete driver can itself have a richer protocol.

Exact replay of the last valid request returns the original entire receipt.
Same-id content conflicts, invalid requests and dispatch-fenced requests do not
overwrite it. A retained `Indeterminate` permanently fences this live owner;
its exact key remains readable and a new key performs no owner call. Cold
construction does not prove a previous backend quiescent. The cache has one key,
so historical deduplication and credit attribution require the host ledger.

The existing head evaluator requires head generation equal to feature batch
generation. This stage preserves that condition; it does not separate feature,
parameter and physical-worker revisions or relabel an old batch. For a
deterministic compatible Encoder, separate heads can have equivalent outputs
while the group removes repeated forwards. Arbitrary stochastic or stateful
drivers need not reproduce the outputs of independent calls; the new profile
defines all group members to consume the same actual forward.

Four controls exercise a real bounded projection driver: independent ports
versus shared group and whole-output equality; group/source preflight before
work; encoder and partial-head failure costs; and indeterminate dispatch fencing.
These are numerical execution controls, not Agentd durable admission or reward
integration. They do not prove source independence, generalization, circuit
discovery, global exactly-once work or a new foundation model.

## Native qualification

The single independent native job `1a2378d51b3-e37d-9e0` completed with authoritative
exit 0, durable complete output, no timeout and no automatic retry. Its raw log
reports **324 tests run: 324 passed, 0 skipped**. The four new projection-driver
controls passed in 0.009–0.017 seconds each. The complete scoped test command
(including build) took 47.740175683 seconds; nextest reports 23.824 seconds.
Final scoped fix and fmt returned 0; tests were not repeated afterward.

The full materialized source inventory contains 10,499 files and explicitly
lists 1,029 sparse omissions. Before test, after test, after fix and after fmt
inventories have the identical SHA256
`9bef12cf08d987e462579db832ced8306067a10b60e9a1fc585f2b957518b85b`.
All 31 overlay source files match that inventory. The pretest formatting changed
presentation only and the qualified local source is
`ce1a450e78e77b6f63e58a426fe9044e09f33a32`.

`inventory_base.json.gz` and the lossless `inventory_deltas.json` reconstruct
all five exact inventory byte streams, including the unformatted input. Raw
logs, the exact submitted runner, source patches and phase receipts are kept.
The archive was produced within the original native job and read in 19 chunks
pinned to one immutable file version, with chunk and whole-file SHA256 checks.
Its SHA256 is `354c228a0c1068f7da108a65320f955c50548be40b6d7e0c3c412867c11e6e0b`.
There was no separate export helper and no second native test run.

The first process API request used a relative executable and was explicitly
rejected with `INVALID_ARGUMENT` before a job id was issued. The corrected
absolute executable used the same operation key and produced the one launched
job above. `native_process_records.json.gz` preserves that rejection and the
actual launch/status metadata. It is not an unknown-job replay.

Run `python3 qualification/cell_action_head_batch_17dd/verify_evidence.py` to
verify retained hashes, the exact current source overlay and the observed raw
qualification result. This verifier does not execute native tests or extend
the qualification to a different source snapshot.
