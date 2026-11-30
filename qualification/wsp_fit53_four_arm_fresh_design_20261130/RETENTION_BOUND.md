# Planned four-arm retention:64-world capacity bound

Status: pre-entropy design revision. This closes an explicit successful-world
**schema bound**, without assuming any compression ratio. The future four-arm
executable must match the field/count contract below and must still pass a
physical preflight. It does not qualify an unwritten program, a cloud CPU, or a
completion time. The original four512-world study and its first scientific
refusal are unchanged.

## Decision and numerical limits

Use64 worlds per new job,64 IID jobs followed by64 OOD jobs, for the unchanged
4,096 worlds per stratum. The complete-state bound is1,317 per world. A new job
therefore has at most84,288 states, within the existing312,500-state job cap.
The complete-study structural ceiling remains10,788,864 states.

For the planned complete four-arm layout:

| Item | Bound in bytes |
|---|---:|
| One complete CURRENT world |6,479,243|
|64 whole worlds with frame and29 group headers |414,680,324|
| Existing group cap |469,762,048|
| Group margin |55,081,724|
| CURRENT hard cap, including failed prefixes |33,554,432|
| Success ledger |581,808|
| Success manifest |34,048|
| Each metadata hard cap |4,194,304|
| Groups + full failed CURRENT + both metadata hard caps |456,623,364|
| Above plus24MiB provider/log/owner allowance |481,789,188|
| Above plus one transient4MiB pending manifest |485,983,492|

The final provider allowance is512MiB. A transient pending manifest belongs to
workspace/failure accounting; it is not silently declared as a33rd successful
scientific artifact. The existing640MiB science workspace and1280MiB envelope
reservation remain independent limits. Source/dependency/compiler/setup files
are already assigned to the existing install/science lifecycle reservation;
the prior620MiB planned workspace peak, rather than the table's artifact-only
number, remains the workspace prerequisite. This is not a new measurement of
that lifecycle.

A64MiB group can hold at least10 worlds even at the uncompressed upper bound,
so at most7 of29 fixed slots are needed. Whole-world zlib is kept exactly as
before: it selects min(raw, compressed), so it cannot exceed the raw bound.
No world is split, dropped, or replaced. The old32MiB single-world cap remains
unchanged.

##1. Weighted state lengths, without reading any graph

The original `capacity_tree.mjs` bounds the unmerged action/outcome path tree.
Its maximum levels are1,4,14,48,140,348,762; total1,317 and1,316 edges. Every
stored merged state and each stored outgoing branch injects into this unmerged
tree. Terminal actions0,4,5 do not create new decision nodes.

A coarse bound charging every state for three observations **and** a pending
request is needlessly loose. The new arithmetic adds history length to the
same path-count recurrence; it does not change scientific graph construction.
A successful completion increases history length; failure does not. It retains
multiplicities, so it is not merging learned or physical states.

For the original state schema: tick, budget and source/due/observation ticks are
one digit; history has at most three records; terminal is false and submitted
is null in this decision DAG. Last symbol is bounded in length by-1.
The permitted reliability values have decimal representations of at most four
characters. Elapsed time is a binary-exact quarter-grid sum, at most9.0, needing
at most four characters. Nonnegative charges are finite and below2;24 ASCII
characters conservatively cover their binary64 JSON representation.
No state field contains a caller string.

A journal F64 tag `{"$f64":"<16 hex>"}` is27 bytes. A canonical state key is a
quoted JSON string, so its size is the original state length plus its property
quote count plus two. The independent expanded-path control constructs these
literal strings directly for all64 delay vectors. The maximum is again the
all-one delay vector:

- original state JSON total:416,234 bytes;
- escaped canonical-key total, before list commas/brackets:466,098 bytes;
- journal-tagged state total, before list commas/brackets:533,253 bytes.

The graph field bounds use these totals plus1,318 list overhead bytes, not
1,317 copies of the longest hypothetical state. Sorting dictionary keys does
not change these ASCII lengths.

##2. Both original and normalized graphs are retained

The serializer remains the existing lossless CURRENT format. Both original
build return and normalized graph remain present. There is no new compressed
state format, inferred key reconstruction, dropped array, or deferred source
replay.

Let n=1,317 and e=1,316. Original arrays use118n bytes: masks6n,
posterior8n, terminal48n, qstar48n, and optimal values8n. Five descriptors
receive160 bytes each. The normalized JSON arrays cost at most434n+5 bytes:
38n+1 for the six bool mask entries,170n+1 for each six-F64 matrix, and28n+1
for each F64 vector. Each graph keeps its own keys/states/order; the order
cost is at most5n+1 bytes.

Each original edge is a tuple of two F64 tags and a four-digit successor:
73 bytes, or74 including an amortized separator. A normalized list edge is
62, or63 with separator. Three outgoing-list containers per node cost at most
11n+1. These counts include zero-probability branches. Each graph separately
receives8,192 bytes for its complete public object and4,096 for remaining
field names, descriptors, schema, initial index, hash and numerical metadata.

Thus original build return is at most1,288,939 bytes and normalized graph at
most1,689,840. This preserves the duplicated graph content explicitly.

##3. Arrays and original report

X85 plus H49 cost1,072n bytes plus two160-byte descriptors. The four arms retain
all returned scores6, logits4, belief1, actions1, values1, occupancy1 and
raw-gap1 arrays:120n bytes per arm,480n in total. The new four-arm evaluator
must keep the returned belief/logit arrays when it merges the original
`vg.evaluate` return; no second forward is allowed to recreate them.

The unchanged original `value_graph.evaluate` report has19 F64 fields, its
fixed diagnostic strings, two SHA strings and bounded counts. The exact tagged
template is1,476 bytes;2,048 including its arm label/container is the assigned
bound. This value is computed from the actual field names, not an estimate
from the old physical world.

##4. Exact-certificate decimal lengths

Every stored finite binary64 number is a dyadic whose reduced denominator
divides2^1074. At tick t the exact policy value/selected advantage denominator
divides2^{1074(7-t)}. This follows by induction: one fee subtraction introduces
at most2^1074 and a transition probability multiplies by another such factor.
Exact occupancy at tick t has denominator dividing2^{1074t}. Consequently
every returned PDI/payoff/mass quantity divides2^7518; summing many dyadics
takes a maximum denominator exponent, not a product of their denominators.

The source reward/fee/mass bounds give absolute magnitude below8 for the
eleven returned Fraction values (including minima and final differences).
The conservative numerator cap is7,524 bits. Exact integer arithmetic confirms
2^7518 has2,264 decimal digits and2^7524 has2,265. Allow2,267 ASCII characters
per numerator/denominator, including a sign, then the11 Fraction pairs,
first32 node IDs, all fixed strings/flags/counts and CPU word fit within64KiB.
This is a binary64 dyadic bound, not an assumption of short displayed fractions.

A stored F64-minus-exact difference has the same denominator exponent bound;
its numerical and hex fields plus two Fraction pairs fit within10KiB. Three
KEEP-relative exact certificates are retained. The EDIT-minus-damped contrast
may be derived from the two stored exact differences and the direct saved
F64 utility subtraction; no fourth exact DP/certificate is introduced.
A fourth10KiB difference record is reserved at final completion.

##5. All successful prefixes and duplicate final result

The original paired loop has five checkpoints per arm, two additional
certificate checkpoints per non-KEEP arm, and WORLD_STARTED/WORLD_COMPLETED:
28 for four arms. The eight construction checkpoints give36 total.
The reports appear in60 cumulative checkpoint copies; the three KEEP-relative
difference records appear16+9+2=27 times. One additional primary contrast
record is reserved at completion, giving28 copies in the byte sum.

Each checkpoint reserves a3,400-byte writer-work snapshot,2,048 bytes of
construction references and512 bytes of header/schema bookkeeping. Each
paired prefix separately reserves3,400 for its own work and7,456 for raw-array
descriptors, head pins, exact-certificate references, original-work deltas and
remaining fields. Original reports and differences are added separately.
The planned loop has four fixed ASCII arm names, no per-state metadata added
to a report, and no growing trace string. The existing Groups work guard
requires a flat nonnegative uint64 dictionary no larger than3,400 bytes.
For a successful world, earlier monotone snapshots cannot be larger than the
checked final snapshot. A failing world remains governed by the32MiB CURRENT
limit; it is never counted as a complete world.

Each exact certificate is stored once as an immutable JSON blob and is also
accounted once inside the final result. The final result also receives four
difference records, four reports and16KiB for all other fields. Seven
construction-observation blobs include their full work,9 original counters,
five-field arithmetic audit and bookkeeping. A generous200 blob/checkpoint
frame limit accounts41 bytes per frame plus the magic. The actual planned
successful layout has fewer than100 such frames.

| Complete-world section | Bytes |
|---|---:|
| Original build return |1,288,939|
| Normalized graph |1,689,840|
| X/H arrays and descriptors |1,412,144|
| Four arms' seven arrays |632,160|
| Three immutable exact certificates |196,608|
| Complete final result including duplicate certificate contents |262,144|
| Seven construction observations |36,344|
| Public schedule and feature report |24,704|
| All36 complete checkpoint records |928,128|
| Up to200 frame headers and magic |8,232|
| **Total** |**6,479,243**|

##6. Group, ledger, failure and whole-owner accounting

Each whole-world group frame costs128 bytes beyond its stored payload; all29
group headers cost20 bytes each. Greedy grouping does not add padding to64MiB.
This gives64*(6,479,243+128)+29*20=414,680,324 bytes.

A success ledger has128 per-world events, three context/initialization events
and one final event. Existing field guards cap their payloads at400,1,024 and
65,536 bytes, respectively; every event has the3,400-byte work snapshot and
a100-byte envelope allowance. The upper bound is581,808 bytes. The manifest
uses at most64*400+29*256+1,024=34,048 bytes. The actual4MiB per-file limits
still apply, including a BATCH_FAILED record. Failure filenames/unknown partial
writers do not authorize resume, replacement or inference.

The final provider cap includes all declared files, logs and owner/bootstrap
records. Current data and a transient pending manifest have separate
workspace limits. Source/installation lifecycle costs remain part of the
whole scientific clock, and official collection/verification is a separate
240CPU/300wall phase; these numbers are not added as though nested counters
were independent.

##7. CPU feasibility remains an empirical prerequisite

The structure gives **work-count** bounds, not seconds. Each64-world job has
at most84,288 semantic/H rows,256 cached-head calls and policy DPs,192 exact
certificates,384 exact policy DPs and192 exact occupancy passes. All work
needed for construction, source validation, environment preparation, framing,
fsync, final readback and cleanup remains charged. There are2,304 successful
world checkpoints before the job-level ledger/manifest operations.

The only already-observed physical comparison is the old three-arm437-state
world: CURRENT1,753,412 bytes, complete frame314,171, body CPU.166577349s.
It reused its complete graph; it did not build a new graph, execute the new
fourth arm, run this cloud host, or measure an entire64-world batch. It cannot
be scaled into a rigorous seconds bound.

The new mapping has128 independent jobs. Aggregate maxima are61,440 scientific
CPU seconds /69,120 scientific wall seconds, plus30,720 collection CPU seconds
/38,400 collection wall seconds. Combined science-plus-readback wall budgets
total107,520s, about29.87h, before queue/transport/release/local preparation.
These are ceilings and failure limits, not a statement that this much work
has happened or that the study will finish in20h. Maximum declared provider
retention is64GiB, requiring explicit durable offload of whole verified jobs.

A source-matching old-world four-arm physical preflight is still needed before
entropy. Its complete counts and measured CPU/I/O must be separate from this
pure arithmetic. Any capacity, deadline, numerical or custody failure keeps
the prefix and blocks confirmation; the remedy is not an unannounced cap
increase or resampling.

##8. Reproducibility and authority

`retention_bound.mjs` and its test enumerate only64 public delay patterns and
integer/string sizes. Four new arithmetic controls ran once in V8, using the
published source/test text with module import/export linkage removed only:
all64 aggregate results match independently expanded paths and literal JSON
strings; report/Fraction lengths,64-world caps and invalid inputs pass.
Observed arithmetic wall252ms; process CPU is unavailable and not reported0.
No model, graph builder, policy DP, entropy or provider call ran.

These controls verify the arithmetic and source-derived shape analysis.
They do not establish provider authenticity, complete four-arm source
qualification, physical durability, or success on future worlds. The new
executable's exact schema, source closure and owned preflight remain DRAFT.
