# Two actual CE owners: frozen implementation, execution pending

**Current evidence is local implementation and synthetic validation only.
No real TRAIN cache, model, final/test split, cloud task or remote scientific
owner was executed by this package.** The software is ready for independent
review and subsequent scheduling once the launch/transport gates are resolved.

Source freeze SHA-256:

    2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4

## Two distinct registered problems

| Name | Training rows | Protected training rows | Writable classes | Features | Vocabulary |
|---|---:|---:|---:|---:|---:|
| full_cache | 2048 | 256 | 846 | 128 | 50304 |
| colab_bounded | first 64 | first 32 | first 16 ordered IDs | 128 | 50304 |

Both begin at zero update. Preparation freshly computes this problem's
trace-scaled lambda and D = -Q^{-1}g0 from the fixed TRAIN cache. It does not
read any saved ray solution or solve alpha. The complete vocabulary tail is
retained; in the reduced problem, discarded writable logits are merged into
that tail. Labels outside the reduced writable set still enter full CE.
The reduced problem changes rows, writable coordinates and lambda. Its
results must be reported separately from the full-cache problem.

Two owners receive disjoint even/odd original row indices. Each request
causes a new local projection and evaluation, returning six unnormalized
sums and two counts. The coordinator divides by global N and M and adds the
ridge exactly once. Owner means are never averaged.

Alpha starts at 0, then 1 if needed. Every subsequent midpoint is determined
by the preceding two fresh owner responses. A missing, unknown, stale,
wrong-source or wrong-packet response cannot advance the optimizer.
The coordinator reconstructs its deterministic prefix from immutable local
records when resumed. That reconstruction does not count as new owner work
and does not read a previous optimum.

The domain is [0,1]; there is no calibration preservation interval in this
experiment. Its reported gap is a floating-point constrained-ray diagnostic,
not a full-head/global certificate or FBSDE inversion result.

## Files

- wire.py: bounded messages, byte identities and frozen source admission.
- prepare_problem.py: fixed TRAIN admission, explicit profile selection,
  tail recompression, fresh Q proposal and two packets.
- owner_worker.py: one fresh local scalar evaluation per request.
- coordinator.py: immutable request sequence, response/transport admission,
  global aggregation and adaptive bisection.
- build_colab_task.py: bounded self-contained source using the ordinary
  code-file contract; refuses sources over 262144 bytes.
- PROTOCOL.json and SOURCE_FREEZE.json: exact problem and source identities.
- test_owners.py and LOCAL_VALIDATION.json: synthetic checks and receipts.

## Deployment order

All paths below are operator-selected absolute task paths. Use a fresh task
directory. Stage the six frozen files and SOURCE_FREEZE.json together for a
configured-host worker. Do not modify a shared environment. The worker needs
NumPy; the controller uses only the Python standard library.

Before Python starts, set OMP_NUM_THREADS, MKL_NUM_THREADS and
OPENBLAS_NUM_THREADS to 1, and use -B. Require the same observed Python and
NumPy version per owner throughout the run. Suggested per-owner limits are
120 seconds and 1 GiB, applied by the outer runtime.

1. Run preparation on the host with the verified original TRAIN cache:

       python -B prepare_problem.py --problem colab_bounded \
         --training /absolute/task/TRAINING_OBSERVATIONS.npz \
         --source-freeze-sha256 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4 \
         --out /absolute/task/new_problem

   Choosing full_cache is an explicit different invocation. Retain the
   PREPARATION receipt and hash the resulting PROBLEM.json. Preparation
   itself is scientific preprocessing and has not been run on real data yet.

2. Start the controller with the exact problem hash and registered origins:

       python -B coordinator.py init --root /absolute/task/new_run \
         --problem /absolute/task/new_problem/PROBLEM.json \
         --problem-sha256 ACTUAL_PROBLEM_SHA --run-id UNIQUE_RUN_ID \
         --owner0 rog --owner1 colab:pft-ce-ray-53fa14228509-cloud-v1 \
         --source-freeze-sha256 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4

   The registered alternate pair is rog and x230. The first immutable
   round_000_request.json is emitted without evaluating either shard.

3. On a configured host, invoke its staged owner through the existing
   Hepta process_start executable/argv API:

       python -B owner_worker.py --packet /absolute/task/owner_0.npz \
         --request /absolute/task/round_000_request.json \
         --request-sha256 ACTUAL_REQUEST_SHA \
         --source-freeze-sha256 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4 \
         --out /absolute/task/new_owner_0_round_000_response.json

   Record the original host/job/request digest. A transient or unknown
   launch must be observed under that identity; it is not a new launch.

4. For the Colab owner, build the complete request source:

       python -B build_colab_task.py --owner 1 \
         --packet /absolute/task/owner_1.npz \
         --request /absolute/task/round_000_request.json \
         --request-sha256 ACTUAL_REQUEST_SHA \
         --source-freeze-sha256 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4 \
         --out /absolute/task/new_owner_1_round_000.py

   Use the already owned provision key with its already verified account:

       hepta-colab-account ACCOUNT_ALIAS \
         --provision-key pft-ce-ray-53fa14228509-cloud-v1 run submit \
         --key UNIQUE_RUN_ID-o1-r000 \
         --code-file /absolute/task/new_owner_1_round_000.py \
         --wall-seconds 120 --artifact OWNER_RESPONSE.json

   Run and observe the returned original adapter job ID. Fetch the small
   declared response artifact and retain the vendor status/download
   evidence. The account launcher preserves the original provision,
   endpoint, kernel and session identities. It supports a subsequent job
   only after the preceding job's state permits it; an unknown job blocks
   progress. Do not route every round through a new allocator.

   Each Colab job uses a Python subprocess, so no notebook-memory cache is
   assumed. The entire input packet is resubmitted with each round and its
   cost must be counted. The builder records exact source and base64 sizes.

5. Retain a transport receipt and the original tool evidence for each
   response, then ingest it:

       python -B coordinator.py ingest --root /absolute/task/new_run \
         --round 0 --owner 0 --response /absolute/task/owner_response.json \
         --transport /absolute/task/transport.json \
         --evidence /absolute/task/tool_evidence.json \
         --source-freeze-sha256 2b7cd7c9b65e76428bd7727f7b5430a9c4130cbbacb537658e4cb8cdcf81add4

   The evidence object has exactly request_call, status_result and
   read_result, retaining the original nonempty structured observations.
   The transport object uses schema pft.physical-ce.transport.v1 and these
   fields: owner, origin, execution_id, execution_state, unknown_replayed,
   request_sha256, response_sha256, evidence_sha256,
   submitted_source_sha256, submitted_source_bytes,
   application_input_bytes, application_response_bytes and
   roundtrip_wall_seconds.

   Compute hashes with wire.digest. Hash the canonical evidence bytes.
   application_input_bytes is the length of wire.canonical(request_call);
   application_response_bytes is the exact response-file length.
   submitted_source identity and size must match the actual submitted code
   and the returned launch-source fields. A successful original runtime or
   vendor receipt must actually support execution_state=succeeded.
   The code validates identities and retains the evidence, but operator
   review of the authentic tool receipt semantics remains necessary.
   Neither self-reported host hashes nor an operator-written metadata field
   is an independent hardware attestation.

6. Ingest both owner responses. The controller then emits the next request
   or RESULT.json. It never guesses a missing response. Preserve failed
   jobs and slower observations alongside successful ones. Per-owner
   observed OS identity and runtime metadata must remain stable and the
   two observed nodes must differ.

## Configured-host binary staging

For an actual packet too large for an inline Colab task, the exposed Hepta
binary_read and binary_upload APIs provide the configured-host path:

- Read at most 65536 bytes per source chunk; pin the returned source version
  on every continuation.
- Forward the exact base64 bytes to binary_upload with the same stable
  upload ID, destination, expected destination version, offset, final
  size and SHA-256 contract.
- Retain every source chunk hash and upload acknowledgement. Commit only
  with the complete size and hash. Verify the published identity.
- After uncertain write acknowledgement, reconcile that same upload and
  offset; do not replace it with a fresh identity.
- Source and packet staging, including base64 expansion and acknowledgements,
  is a separate measured cost. It is not represented by a packet file's
  size alone.

No binary upload or owner staging was executed while preparing this code.

## Validation and present operational gates

Five synthetic tests passed after freezing, in 4.161 seconds. They compare
fresh owner aggregates to independent full-vocabulary softmax formulas,
cover unequal partitions and outside-writable targets, compare the adaptive
solver with the SHA-pinned reference, refuse cancelling per-row NLL errors
and stale/duplicate/unknown responses, and execute the generated Colab
program locally on synthetic bytes only.

A separate synthetic capacity check used the actual reduced dimensions
64/32/128/16/50304. Its two complete source payloads were 107949 and 107921
UTF-8 bytes, within the 262144-byte cap. These are synthetic capacity
measurements; the real packet and source sizes must still be measured and
admitted before dispatch.

Actual runtime readiness, real packet preparation, source/data staging,
authentic two-owner execution and complete cost accounting remain open.
The read-only package probes returned launch_unknown; they have not
qualified either host's Python/NumPy environment. Their original identities
are retained in CLOUD_INTERFACE_REVIEW.json.

A workspace just fmt attempt could not run because just is unavailable.
Only Python research code and its protocol/docs were authored; no Rust
source was changed.

The run reports end-to-end wall time, per-owner work and saved application
traffic separately. It does not claim parallel speedup, decentralized
autonomy, communication privacy, fresh model quality or a new holdout gain.

