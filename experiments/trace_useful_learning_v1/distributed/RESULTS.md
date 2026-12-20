# Actual heterogeneous two-host Q48 aggregation probe

**Result:** two configured hosts executed the same bounded integer worker on
different synthetic samples. Both jobs succeeded with exit code 0 and complete
stdout. All **169 Gram entries and 39 RHS entries** in their summed results
exactly match an independently implemented centralized reference; maximum
integer difference is **0**.

This is actual execution on two hosts under one controller. It does not
establish independent validators, physical-user independence, production WAN
consensus, real agent training, or proof of useful work.

## Inputs and execution

The input is the existing benchmark's synthetic seed 101: 432 distinct sample
IDs, 12 Q24 features, and 3 observed numeric action targets. Even flattened row
indices went to `main`; odd indices went to `desktop`. Each host received 216
rows spanning the original generated groups. These new partitions differ from
the benchmark's eight original shards. No real user or third-party trajectory
was collected.

| Host alias | Worker runtime | Input bytes | stdout bytes | Rows | Status | Exit | Complete |
|---|---|---:|---:|---:|---|---:|---|
| main | Darwin, Python 3.9.6 | 53,424 | 4,272 | 216 | succeeded | 0 | true |
| desktop | Linux, Python 3.12.3 | 53,488 | 4,294 | 216 | succeeded | 0 | true |

Each process used `/usr/bin/python3 -I -S -c <worker source>`, a 60-second
timeout, and nice adjustment 10. A stable source-and-input-derived idempotency
key was used once per host. The worker uses only the Python standard library,
one thread, and arbitrary-precision integer arithmetic; it performs no file,
environment, network, subprocess, accelerator, or BLAS access. All resulting
integers fit signed i128. The worker's own CPU-time observations were 0.003605 s
and 0.009400324 s respectively. These are single small arithmetic observations,
not comparative CPU performance estimates or model-training benchmarks.

Remote launch, status, and output retrieval use the controller/MCP/SSH path.
Their overhead is not direct Cell-to-Cell latency or gossip throughput. No
end-to-end token-training speedup, network-rate estimate, or decentralization
reward is inferred from this probe.

## Verified mathematical relationship

For each row, the worker augments the feature vector with the Q24 constant
`2^24`. It returns exact unit-weight, unregularized moments:

\[
G^{(h)}_{jk}=\sum_{i\in I_h}z_{ij,q24}z_{ik,q24},\qquad
H^{(h)}_{ja}=\sum_{i\in I_h}z_{ij,q24}y_{ia,q24}.
\]

All entries have Q48 scale. The RHS is explicitly **feature-major**; native
action-major consumers must transpose its orientation. Contract hashes bind
the common encoder, feature schema, normalization, target units, generation,
action IDs, original prior, and regularization metadata. No host adds a local
ridge prior to its moments.

The local reference uses column dot products, independently of the remote
worker's row-update loops. It checks both individual-host results, exact sample
coverage, disjoint sample IDs, input and contract hashes, and every merged
integer against the centralized 432-row result. `verification.json` records the
successful result and the moment digest. Exact deduplication here concerns
declared synthetic sample IDs; it does not authenticate independent real users.

The optional native refit was not performed in this probe: its temporary binary
was no longer available after executor reconnection. The earlier native
benchmark remains separately retained in `../evidence/`. This probe validates
cross-host statistics, not a new direct remote-statistics ingestion endpoint.

## Reproduction and retained evidence

From the repository root, verify all retained receipts without any remote call:

```sh
python experiments/trace_useful_learning_v1/distributed/run_local_reference.py
```

`--prepare` deterministically rebuilds the two inputs and manifest from
`../evidence/native_input.json`. To reproduce actual remote execution with the
same MCP service, use `process_start` once for each configured host with the
manifest's executable, idempotency key, and timeout; set `args` to
`["-I", "-S", "-c", <exact worker.py text>]`, `stdin` to the corresponding exact
input-file text, and `nice` to 10. No shell command is involved. Obtain the
authoritative terminal status using `process_status`, then read stdout and
stderr from offset 0 using `process_read` with limit 16384. Successful receipts
require exit 0, `output_complete=true`, EOF, every stdout byte retrieved, and
empty stderr. Exact retries with the same idempotency key reconcile the same
durable job rather than count another replication.

`manifest.json` preserves worker/reference source hashes, both input hashes,
the original source-input hash, bounds, partition rule, and stable keys.
`main_receipt.json` and `desktop_receipt.json` preserve only the host alias,
job ID, terminal status, exit code, completeness, and original mathematical
stdout. Remote job directories, SSH destinations, environment data, and other
transport metadata are excluded. These receipts are reproducible operational
evidence under the same controller, not cryptographic third-party attestations.
