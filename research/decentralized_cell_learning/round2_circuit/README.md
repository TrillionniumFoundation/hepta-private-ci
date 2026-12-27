# Native physical conditional Cell execution

## Result and adoption

**Physical conditional execution is demonstrated for this retained native
Cell-head panel. This learned router is not adopted.** Lazy and eager return
exactly the same sixty scores and selected action digests, while lazy omits
80% of child-head evaluations. Direct pooled still has better classification
quality and lower measured end-to-end cost. The development-only gate keeps it.

The primary experiment completed six controls plus 36 native executions
(six warm-ups and thirty measured runs). Every score matches an independent
Python unbounded-integer reference. A separately predeclared journal-buffering
follow-up completed six more controls and 36 more executions. A third study of
the qualified shared-router API completed another six controls and 36 runs.
All outputs remain exactly equal to the primary reference. A fourth,
predeclared reusable-router-group study adds 144 benchmark runs across four
fixed query prefixes and six controls. The complete package retains **276
research driver invocations**: 252 benchmark runs and 24 controls. The prior
126-invocation package, code/docs and publication manifest remain frozen under
`reusable_group/` alongside the unchanged original result/source archives.

This closes the earlier experiment's narrow gap: all senders are no longer
precomputed before a logical selection. It does not establish emergent neural
organization, distributed training, useful-work rewards or a foundation model.
The experiment uses cached features and an explicit, limited adoption gate.

## Frozen quality experiment

The retained public MASSIVE-derived panel contains 114 admitted training rows,
472 development rows and 2,318 test translations representing 232 original
source requests. This test panel was already used in earlier research; it is
not fresh hidden data and the translations are not independent users. All 63
features and all 60 action classes remain intact.

A post-result descriptive coverage audit finds that the admitted training set
contains 114 distinct source requests but only 38 of the 60 labels. The four
local shards contain 37/25/25/27 rows and 25/19/19/21 distinct labels. This
further limits the scope of the demonstration; the audit caused no refit or
selection change. Full sixty-class evaluation was retained throughout.

Five ridge experts are frozen: pooled and four training-language shards.
Value and uncertainty rows remain zero templates; they are not learned or
calibrated critic/uncertainty heads. No receiver head or latent translator is
trained in this particular experiment.
The router learns out-of-fold squared-score-loss utilities; every translation
of one source stays in one fold. The five predefined pooled-bias candidates
select bonus 0.3 on development data. The router scores 127/472; pooled 133/472.
The fixed expert and the frozen adoption gate both select pooled before the
new test correctness is computed.

| Arm | Test correct / 2,318 | Accuracy | Score MSE per action | Router / child calls per query |
| --- | ---: | ---: | ---: | ---: |
| pooled | 530 | 22.865% | 0.01839246 | 0 / 4 |
| fixed | 530 | 22.865% | 0.01839246 | 0 / 4 |
| random | 378 | 16.307% | 0.01926902 | 0 / 4 |
| dense mean | 470 | 20.276% | 0.01625279 | 0 / 20 |
| learned lazy | 512 | 22.088% | 0.01840826 | 4 / 4 |
| learned eager | 512 | 22.088% | 0.01840826 | 4 / 20 |

Against pooled, learned selection fixes 2 errors and introduces 20. Both are
correct on 510 translations and wrong on 1,786. Learned expert choices are
`[2154,35,51,25,53]`. The label-aware ceiling from choosing any correct expert
is 899/2318; this is a diagnostic, not an achieved route or selection criterion.
Dense mean lowers squared-score loss but also lowers classification accuracy.

Language and source-cluster details are in
[analysis_attempt_01/RESULTS.json](analysis_attempt_01/RESULTS.json) and
[analysis_attempt_01/per_source.csv](analysis_attempt_01/per_source.csv).
No significance or independent-user generalization claim is made.

## Physical execution and primary costs

The driver compiles the unmodified native `cell_circuit_route.rs` by source
path, linked against actual full-workspace Cargo-built neuron/types libraries.
Four policies emit 16+16+16+12 actions. Each evaluates its router and binds its
decision to its own candidates, request, features and roster. Decisions are
journaled and synchronized before selected-child calls.

Per 2,318-query batch, lazy performs 9,272 router and 9,272 selected-child calls,
with no unselected direct-head call. Eager performs those same calls plus
37,088 extra direct-head calls. Both perform 2,318 cached-feature driver
invocations. Child calls fall 46,360→9,272 and total head calls 55,632→18,544.
These count actual native calls; the poison control further checks omission.

Pooled/fixed/random fit the same 6,048-feature-product upper budget as lazy,
using 4,284 products. Dense mean uses 21,420 and is a larger-budget reference.
[BUDGET_ACCOUNTING.md](BUDGET_ACCOUNTING.md) distinguishes these exact shape
counts from hardware FLOPs, energy or a wall-time deadline.

| Primary arm | Median process ms | Observed range ms | Median child CPU ms |
| --- | ---: | ---: | ---: |
| pooled | 138.911 | 93.556–184.037 | 124.768 |
| fixed | 123.958 | 114.868–217.047 | 118.855 |
| random | 248.168 | 82.736–492.723 | 237.009 |
| dense mean | 380.874 | 334.855–451.313 | 350.620 |
| learned lazy | 511.869 | 389.646–898.456 | 491.854 |
| learned eager | 841.579 | 534.020–1630.019 | 756.936 |

Process costs include parsing, model validation, batching, native inference,
binding, journal writes/synchronization, serialization and output transport.
Compilation and training are separate. Every request is 1,471,093 bytes;
learned journals are 2,951,372 bytes per batch. Replies are approximately 1.612 MB
for lazy,1.628 MB for pooled,1.447 MB for random and 4.097 MB for dense mean.
Dense replies retain every child digest, so their extra serialization cost
must not be attributed entirely to arithmetic. These are local file/pipe
bytes, not network measurements. All arms load the complete model bank; a
dedicated pooled deployment could reduce startup cost further.

All five cyclic measured repetitions, including slow runs, are retained.
Concurrent team work included four-job native compilation/tests; no CPU
isolation is claimed. Even identical fixed/pooled computation has different
observed medians. Timings describe this host and batch, not per-user latency
or distributed scaling.

## Buffered-journal follow-up

The original source wrote JSON tokens directly to `File`. After freezing that
result and archiving the source, the follow-up changed only the journal to a
65,536-byte `BufWriter`: flush, synchronize the underlying file and parent
directory, then execute children. Native library hashes, route source, models,
queries, counters, journal contents and selected outputs remain unchanged.
The models and adoption decision were not adjusted.

Both preserved binaries were compared contemporaneously in the predeclared
six-configuration cyclic order, including pooled from each binary.

| Configuration | Median process ms | Median CPU ms | Median batch/route/journal ms |
| --- | ---: | ---: | ---: |
| unbuffered pooled | 116.484 | 109.516 | 10.994 |
| buffered pooled | 93.501 | 91.413 | 9.560 |
| unbuffered lazy | 363.096 | 357.320 | 239.120 |
| buffered lazy | 188.821 | 182.655 | 81.483 |
| unbuffered eager | 647.390 | 632.571 | 341.955 |
| buffered eager | 382.838 | 374.908 | 105.411 |

Buffering improves observed learned-path costs while still leaving lazy slower
and less accurate than pooled. The unaffected pooled mode varies too; these
measurements are not a universal speedup factor. No filesystem syscall counter
was collected. Full observations:
[buffered_followup_attempt_01/RESULTS.json](buffered_followup_attempt_01/RESULTS.json).

## Shared-router follow-up: fewer native forwards, no latency win established

The production API now evaluates one complete immutable router for up to 32
policies while constructing a separate, fully bound decision for each policy.
Its 110 native package tests pass, including seven new shared-router tests;
the final source equals the tested source. The qualification and gate records
are retained under `shared_router_qualification/`.

The research comparison uses that exact source with two builds of the same
driver: per-policy evaluation and grouped evaluation. It passes all six
controls and all 36 benchmark runs. Every full journal, every selected action
digest and every score equals the original primary reference. For each batch,
router API/forward completions fall from 9,272 to 2,318; policy decisions and
selected-child calls stay at 9,272. Full sixty-class outputs are retained.

| Shared-router study | Median process ms | Median CPU ms | Router forwards per query |
| --- | ---: | ---: | ---: |
| per-policy pooled | 113.115 | 105.123 | 0 |
| grouped-build pooled | 113.354 | 111.509 | 0 |
| per-policy lazy | 339.765 | 315.555 | 4 |
| grouped lazy | 627.008 | 321.691 | 1 |
| per-policy eager | 625.657 | 461.571 | 4 |
| grouped eager | 606.973 | 566.301 | 1 |

**The lower native forward count did not establish an end-to-end timing win.**
Grouped lazy is slower by the observed wall median and similar in CPU cost;
grouped eager has a slightly lower wall median but higher CPU cost. No slow
run is removed or substituted. CPU isolation was not imposed. No new routing
parameter or model is selected from these results; quality remains 512 versus
pooled's 530, and adoption stays pooled.

The production source SHA256 is
`d43397b1ca991aa73fe6a44e8325fd9d3a97fe3399efaca3e25ca422af0735e5`,
qualified at commit `4481b10b9d5a463c05434a9c60ece32499690bd8`.
The same frozen neuron/types libraries are reused with this explicit source
overlay. Per-policy/grouped binaries are in builds 03/04 with exact source
snapshots; their hashes are respectively
`e431b867e83d266770ff2cea3df83ebb51601f86a6def747d44d3acccf8e12b5`
and `0770fc4b4d46e4837d00d01d83a96998cab39c5c578c00b800c76e5da62f3d6d`.
[SHARED_ROUTER_PROTOCOL.md](SHARED_ROUTER_PROTOCOL.md),
[SHARED_ROUTER_EQUIVALENCE.md](SHARED_ROUTER_EQUIVALENCE.md) and
[shared_router_followup_attempt_01/RESULTS.json](shared_router_followup_attempt_01/RESULTS.json)
retain the predeclared comparison, equivalence argument and every observation.

## Reusable router group: construction cost and noisy timing evidence

`CellCircuitRouterGroupV1` consumes and owns 1–32 policies, validates complete
router equality once, and reuses the same private numerical/decision builders.
There is no mutable policy escape or serialization bypass. Every new batch
still executes one native router; selected dispatch keeps the original policy,
request, feature and roster checks. The complete release package gate passes
118/118 tests with zero skips, including eight new group tests.

Both builds use identical qualified source and library pins. At N=2318,
one-shot/reusable route-call medians are 5.520/4.806 µs per query for lazy and
6.823/5.780 µs for eager. Group construction medians are 0.751/0.801 µs.
The predeclared conditional break-even formula yields 2/1 queries, respectively.
These are finite-sample estimates; actual N=1 eager including construction is
slower, and N=16 lazy/N=256 eager show route-cost reversals.

Full process wall medians are 201.346→176.097 ms for lazy and
297.489→280.638 ms for eager. However, pooled performs no group construction
or router evaluation and also varies 114.812→75.871 ms. The shared-host noise,
overlapping ranges and smaller-prefix reversals prevent a dependable causal
end-to-end speedup claim. All native counts, bytes, full sixty-class outputs,
journals, slow observations and failures remain available. Quality and pooled
adoption are unchanged.

[reusable_group/RESULTS.md](reusable_group/RESULTS.md) reports every prefix,
constructor cost, amortized route cost, full timing ranges, invariants and
qualification. The first build's SIGKILL and the corrected accidental inclusion
of generated JUnit output in the source inventory are retained explicitly.
All 10,448 actual source/build-context files match before tests and after
fix/format; no tests were rerun after fix/format. Builds 05/06 contain the exact
new source snapshots and paired executables.

## Controls, provenance and preserved failures

All four experiment stages pass their six controls: unselected poison head omitted;
eager poison fails; selected poison fails; wrong expected head digest rejected
before encoding; changed request rejected; changed features rejected. The
poison is a valid model whose output exceeds the native range on this input.
Normal and failure responses/journals are retained losslessly as gzip files
with hashes and byte lengths in per-process receipts.

The full workspace is pinned to merge
`ca83ebc3f6d0168e490a6561c6d6261f456d9c91`; no package source, dependency manifest
or lock was edited for these two builds. Imported route SHA 256:
`2006fc82c39ab3c3c0359b5eb96217630d3b06698c4a9cb5705056f2e8d2befe`.
Rust 1.96.0 built both executables with `--locked --offline` after the shared
cache was populated. Commands, compiler version, source/library/binary hashes,
logs and exact source snapshots are in each `build_attempt_*` directory.
Those first two source snapshots precede the shared-router overlay. The current
driver is buffered and supports both per-policy and grouped evaluation.
The separate `reusable_driver.rs` adds paired constructor/route timers and the
owned-group adapter; the original numerical choices remain unchanged.

Primary binary SHA 256:
`2d2550b11d88a50173078edc692729beebc2f9b5f13a01840ed71084fdf6e761`.
Buffered binary SHA 256:
`6f055c87f39efc829207aaf7800a5c942b6627a5e4b7e9b872ef04deaabf456c`.
Cargo/link elapsed 30.156 s/5.511 s initially and 1.939 s/5.585 s with the cache.
These are compilation costs, not training or inference speedups.

Before test scoring or native execution, review found initial out-of-fold
utilities used floating scores instead of required Q 24 scores. Original
preparer, inputs and freeze are retained under `failed_preparation_float_oof/`.
The correction changed numerical router parameters but none of the candidate
development results or adoption; no protocol search was expanded. Remote H
transport also timed out. Its uncertain effects and local-toolchain fallback
are recorded in `TRANSPORT_FAILURE.json`.

## Complete evidence in a smaller publication pack

All original local stdout, journal and stderr files remain intact. The frozen
content-addressed `evidence_pack/` losslessly reconstructs all 327 native
records, including every timing-bearing response and failure. It stores
repeated row arrays/journals once: 121,890,187 bytes of original gzip/plain
containers become 5,158,817 bytes of pack files. Packing verified every
reconstructed uncompressed byte against the retained originals. Gzip container
bytes may vary with a different zlib version; original container hashes are
also recorded. No native response bytes or slow observations are discarded.

The completed fourth study extends the package in `evidence_pack_v2/`: **728
exact raw records**, 37 unique bodies, and 5,761,901 packed bytes representing
166,784,141 bytes of retained original containers. Both packs are kept. The
new publication manifest inventories the complete four-study deliverable;
`reusable_group/PRIOR_PUBLICATION_MANIFEST.json` preserves the earlier one.

```sh
python evidence_pack.py verify evidence_pack_v2
python evidence_pack.py unpack evidence_pack_v2 NEW_RESTORED_DIRECTORY
```

Scoped ignore rules keep duplicate full local archives and executables out of
an accidental broad Git add. Their hashes remain in receipts; native sources,
build snapshots, frozen inputs, reports, protocols, per-run receipts and the
complete raw-byte pack are publication artifacts. Original executables stay
available locally, with full build inputs retained for reconstruction.

## Reproduce and interpret

Frozen `inputs/` reproduce execution without sending test labels to the native
binary. `prepare.py` separately refits from the pinned parent fixture with its
recorded NumPy version; bit-identical refitting across numerical stacks is not
asserted. Output directories are create-only.

```sh
python build_native.py WORKSPACE TARGET NEW_BUILD_DIRECTORY
python execute.py NEW_BUILD_DIRECTORY/native_driver inputs NEW_EXECUTION_DIRECTORY
python analyze.py inputs NEW_EXECUTION_DIRECTORY NEW_ANALYSIS_DIRECTORY
```

`HEPTA_TOOLCHAIN_BIN` may name a direct Rust 1.96 installation; otherwise the
builder uses Rustup `+1.96.0`. Set `HEPTA_SHARED_ROUTER=1` to build the grouped
variant against the qualified native source. Restore the corresponding
`SOURCE_SNAPSHOT.tar.gz` into an isolated matching workspace to rebuild an
earlier source version. The paired
runner `buffered_followup.py` accepts original binary, buffered binary, inputs,
primary execution directory and a new output directory.

For the reusable-group comparison, set `HEPTA_DRIVER_SOURCE=reusable_driver.rs`
for both builds and set `HEPTA_REUSABLE_GROUP=1` only for the reusable variant.
`reusable_group_followup.py` accepts one-shot binary, reusable binary, frozen
inputs, primary execution directory and a create-only output directory.
`reusable_group_report.py` renders the complete retained observations. Restore
the corresponding exact source snapshot to reproduce the paired compilation;
the complete qualified mirror also includes earlier validated learning-ledger
files, which differ from the previous study's mirror and are recorded in
`reusable_group/PAIRED_BUILD_CHECK.json`.

[PROTOCOL.md](PROTOCOL.md), [BUFFERED_FOLLOWUP_PROTOCOL.md](BUFFERED_FOLLOWUP_PROTOCOL.md)
and [EXECUTION_BOUNDARY.md](EXECUTION_BOUNDARY.md) contain the hypotheses,
equivalence proof, conditional router-loss bound and limitations. Runtime
adoption of the new API, useful trajectory routing, production recovery/currentness,
network scheduling and economic attribution remain separate work. Numerical
digests are not production authority, and all original system blockers have
not been closed.
