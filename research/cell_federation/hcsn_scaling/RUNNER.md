# Fixed-N scale runner

This runner implements the future experiment registered in
[NEXT_PROTOCOL.json](NEXT_PROTOCOL.json), under the separate
[IMPLEMENTATION_PROTOCOL.json](IMPLEMENTATION_PROTOCOL.json). It does not change
the old four-Cell protocol or relabel its results.

From the repository root, an individual case is invoked with:

```sh
python3 -m tools.hcsn.direct_stem_20261227.hia_renewal.qualify_scalable_circuit \
  --backend native --cells 16 --scheduler atomic_batch --output NEW_OUTPUT_PATH
```

The retained existing ELF requires Linux x86-64. The explicit `integer` backend
runs the independent integer reference on supported Python hosts. There is no
fallback from native execution. Every output directory must be new.

Run each of N=4,8,16,32 under both `serial` and `atomic_batch`.
The serial case executes 64*N global transitions with one block per transition.
The atomic-batch case executes 256 transitions with N/4 sequentially computed
blocks and one complete publication. Both perform 64 updates per Cell and
128*N scalar native calls per native case. All eight cases total 15,360 planned
scalar native calls. This is not physical parallelism.

The 4096-word edit is unchanged in every main case. Serial N=32 must refuse it,
retain generation zero, and still execute all its completed state transitions.
Its peer-influence witnesses must remain zero. Other cases must admit the fixed
endpoint and exhibit actual cross-Cell influence. Cases with different admitted
topologies cannot be treated as identical workloads for a speedup claim.

## Evidence and failure boundary

Each case records the actual source hashes and fixed protocol hashes before
executing its independent reference probes. Only after those probes pass are
main workers created. Native workers each own an unchanged NativeReturnPrefix;
request and raw outcome durability precede assertions and later invocations.

The main journal retains complete routing factors once per version, full exact
fixed points, all old-state reads, full resulting states, proposal decisions,
reference faults, native wrapper outcomes and per-worker timing intervals.
Canonical records are checksum-linked, capped, fsynced, and fully read back.
Reference probes have explicit scopes, so their work is separate from the
registered main trace and actual native-call counts.

A backend-block failure retains the old clock, state, active generation and
pending endpoint, and poisons the core. A later scientific comparison or output
failure reports the actual state already completed by the core. It does not
retroactively erase a transition. Failed runs retain FAILURE.json and every
available durable prefix; external process status remains independently required.

Whole-case clocks include preparation, probes, execution and journal readback.
Worker intervals include native-return journaling but exclude wrapper journal
writes. Batch latency includes sequential computation and wrapper evidence.
Serialized request/response byte counts are actual logging payload sizes, not
network traffic. Model and external orchestration costs remain unknown.

All Cells reside in one process, with deliberately aged reads. This does not
measure distributed networking, train dense model weights, demonstrate online
Cell birth, learn semantic circuits, or adopt runtime/reward policy.
