# PFT snapshot cache: review boundary and reproduction

## Concrete change

The parent source at commit
`0971d735fae7036c5d931e88f9c5b6da26cf894c` reparses and validates every
admitted batch, accumulates all FP64 sufficient statistics, and solves again on
every snapshot request. A repeated reader therefore repeats work even when the
ledger has not changed.

The cache retains one successfully completed snapshot per `StatisticsLedger`
instance. A byte-identical manifest can return an independent copy without
another packet parse, PSD/rank validation or solve. A strict append to the
canonical sorted batch prefix can reuse the accumulated statistics, validate
and add the suffix in the original order, then run the unchanged solver.
Every other manifest change uses the full reconstruction path.

This is a reduction in repeated statistics processing. It does not change the
ridge objective, the model class, admission criteria, candidate serialization,
or a model-quality threshold. No BP speedup or foundation-model claim follows.

## Cache identity and database consistency

Each call first validates a fresh copy of the complete representation contract.
Its digest must equal the instance's constructor-time identity. It then checks
the stored canonical contract bytes, reads the declared head, and reads all
`id`, `body`, `digest` rows in a single explicit SQLite read transaction.

The key is the complete canonical contract plus the sorted tuple of
`(batch_id, recorded_payload_digest, SHA256(raw_body_bytes))`. The ID and digest
are retained exactly; the hash covers the complete raw stored body, including
any noncanonical whitespace or numeric representation. The cache cannot use a
recorded head alone as evidence that the raw database body is unchanged.

An identical key reuses a complete successful result. A longer key reuses an
old prefix only when every old tuple is identical in its original canonical
position. A lower-sorting insertion, deletion, changed digest or changed raw
body rebuilds; an invalid contract or batch is rejected. A fresh process or
fresh instance starts with no cache and performs the original validations.

The instance `RLock` serializes snapshot readers and cache publication. SQLite
provides the cross-connection read consistency. The lock does not claim to
serialize another process or replace the explicit database transaction.
A concurrent append becomes visible in the current transaction or the next
one according to SQLite's snapshot rules; an old head is never paired with
newly read contribution bodies.

## Numeric and object integrity

The original batch validation and `solve_normal` functions are unchanged.
The full path still begins with FP64 zero arrays and adds validated batches
in `ORDER BY id` order. A suffix begins with copies of the same already rounded
FP64 prefix arrays and performs the same additions in the same order. The
regularizer is added by the original solver once globally.

A new cache entry is published only after all new rows, accumulations, the
solve, the finite-candidate check and complete result construction succeed.
The previous cached arrays are never updated in place. Any exception clears
the cache and is re-raised, preserving its original exception type and cause.

A copied contract is used to build each new candidate. Cache publication
deep-copies the complete retained graph; exact hits also deep-copy the return
value. Returned contracts, weight lists and NumPy arrays therefore share no
mutable object with the ledger contract or cache. Appending copies the retained
arrays before adding anything.

## Resource and trust boundary

At most one snapshot and its manifest are retained. Caching is disabled when
the result contains more than 1024 batch entries or its retained object graph
exceeds 16 MiB. The graph count includes dictionaries, keys, values, tuples,
strings, bytes, Python numbers, candidate weight lists and owning NumPy arrays.
Objects referenced more than once are counted once. NumPy array buffers are
included in `sys.getsizeof` because the retained arrays own their buffers.

The 16 MiB limit is a retained-cache limit. It excludes transient SQLite row
materialization, parsing and solver work arrays, the temporary copy during cache
replacement, the caller's independent result, Python allocator overhead outside
the counted graph, and the rest of the process. It is not a whole-process peak
memory bound. Above either cache bound the full original numerical path remains
available and no completed cache entry is retained.

Every call still reads and hashes the complete raw manifest. It is not an
O(1) snapshot algorithm. With randomly ordered batch IDs, new batches often
insert before the last retained ID and require a complete rebuild. TCP framing,
JSON serialization, database access, copy costs and actual solves remain in the
applicable path.

This cache does not authenticate contributors, authorize callers, verify
signatures, check the external truth of sample identities, or award useful-work
credit. It does not add a new guarantee for the existing `samples` table.
Admission and the established sample uniqueness behavior remain unchanged.

## Regression controls

`pft_snapshot_cache_tests.SnapshotCacheTests` adds ten explicit controls to the
original 27, producing 37 expected tests in `pft_online_regression.py`:

1. Canonical append and repeated reads match a cold instance exactly, with an
   independent augmented least-squares weight reference.
2. Earlier insertion and deletion force full validation in canonical order.
3. Changed raw body bytes are detected even when the recorded head is unchanged.
4. A valid body/digest replacement under the same batch ID rebuilds.
5. Both in-memory and stored contract/epoch changes are checked before an exact hit.
6. Returned contracts, weight lists, counts and arrays cannot contaminate reuse.
7. Both retained byte and batch limits disable caching without changing the result.
8. Real FP64 accumulation overflow and a solver failure cannot publish partial
   state, and a subsequent valid request can recover.
9. Four concurrent readers share only a successful internal snapshot and receive
   separate mutable outputs.
10. A real loopback TCP reader notices a different connection's append.

The original suites, fixed baseline fixture and count assertions are preserved.
The new suite is included through `SUITES`; the benchmark is listed in `CORE`,
and this note is included in the frozen source inventory. The workflow watches
both new Python files and formats them alongside the existing sources.

This note specifies the controls and does not itself attest that a run passed.
Use the exact-head driver's `RESULT.json`, test logs and frozen source manifest
to assess an execution.

## Reproducible overhead comparison

Run `pft_snapshot_benchmark.py` with a retained packet fixture of this shape:

```json
{
  "schema": "pft-snapshot-cache-input-v1",
  "contract": {"...": "complete original contract"},
  "packets": [{"body": {"...": "original batch"}, "payload_sha256": "..."}],
  "source": {"...": "actual provenance, external pins and reproduction checks"}
}
```

Do not rename or sort the fixture's batch IDs to increase hit rates. The script
keeps the supplied sequence and separately tests its reverse. The result records
that sequence, all payload digests and the exact input-file SHA256. At least two
unique batches are required. Use the exact parent statistics source (Git blob
`4d925307ba62634cdf70902288738fe2cac8f623`) and unchanged linear solver
(`04e8c40eab4d57145b059d0befc8b944cd1e39ec`); the script checks both before loading
the comparison implementation.

For the retained historical n8-s17011 input, the true batch IDs are
`shard-0` through `shard-3`, containing 16, 32, 48 and 96 rows respectively.
The historical contract has dimension 41 and 3 outputs. The Chain evidence
archive is
`evidence/pft-causal-feature-readout-20261129/causal-feature-evidence-v1.tar.gz`
at commit `7b84a9b008bd8f2237b8b1edb086b88cbb14e050`, SHA256
`f12a40f396c0232f9fbab7551dc35d25d0e2753dc062fa0b9a8a7c158c6860ea`.
Use only its selected training members. The original candidate's
`head_material_canonical_json` binds the original batch IDs and payload digests.

If packets must be regenerated from the original shards, the source pin is the
SHA256 of each original shard file, and row IDs are the canonical digest of
`[original_train_cache_sha256, shard_index, row_index]`. Compare every resulting
payload digest to the retained candidate manifest. A different BLAS runtime may
produce different low-order statistic bits. If any digest differs, record that
fact and treat the result as a comparison on regenerated training statistics;
do not label it an exact historical packet replay. Held-out inputs and quality
gates are not part of this benchmark.

Example invocation, with externally retained file paths and digest:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python -B -m qualification.hcsn_closure_20261124.pft_snapshot_benchmark \
  --packets /absolute/packets.json \
  --expected-packets-sha256 RETAINED_PACKETS_SHA256 \
  --parent-source /absolute/original_pft_statistics.py \
  --output /absolute/new-result-directory \
  --transport direct --trials 5 --repeats 10
```

Repeat with `--transport tcp` and a new output directory to include the complete
loopback RPC, framing and serialization. Output must be outside the source
checkout and is create-only.

Counters run in a separate untimed replay. Timed replays do not wrap numerical
functions, and the order of the parent and cached implementation alternates
between trials. Every corresponding candidate, weight hash and, for direct
reads, every aggregate-array byte hash must agree. Results retain each trial,
medians, admission times, runner-main wall time, source hashes and runtime/BLAS
identity. The cache path counts distinguish unchanged hits, strict-prefix hits
and rebuilds under the actual supplied IDs.

The timed boundary is `snapshot()` or the complete loopback RPC. Input
preparation, packet admission, imports, service startup/shutdown and database
creation are outside that narrow timer. They are not silently counted as
training speedup; admission time and runner-main wall time are reported
separately. The runner-main clock also excludes imports and argument parsing.
No acceptance threshold is selected from the observed timings.
