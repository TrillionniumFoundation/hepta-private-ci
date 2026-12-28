# Immutable readback cache: explicit successor contract

This is a new source-only successor to FULL94 manifest
d4e3d6aec925c06d20ffb16efb9f56a762e7d1f49f0f086f31e5dc14420e3c19.
The complete external B R1 parent remains
0610c433831d16eb128b581d38ae58d8b969263bfae036583caecc84393f4c0f.
The old B failure and the running FULL94 source/output are not changed.
No candidate, codec, Encoder, GraphView, Store, target, numerical helper or
qualification has been imported or called by this authoring task.

## Observed problem and finite hot path

The exact published FAILED_PREFIX/PROCESS/RECEIPT originals are preserved in
provenance/B_TOP2_failure. The deadline interrupted after_closed readback_all,
through GraphView.validate/materialize and _pool_value word hashing. Actual
wall was 7200.017076370015 s; self user/system CPU were 1062.018678 and
19.915089 s; max RSS was 384212 KiB. The stack identifies the interrupted
path, not the unique cause of the entire wall time. I/O and scheduling are
not excluded. Before, proposal and an after prefix had already occurred.

A successful frozen FULL94 schedule has 73 Stores and 111 readback passes:
three main passes, 36 generation lanes with seal plus close (72), and
36 score lane closes. The main Store holds closed-lane references; it does
not re-expand all lane graphs. Failure cleanup counts are recorded as actual
counters, never assumed to equal this success schedule.

The old implementation reconstructs a GraphView for each entry on every
pass; validate and materialize separately call full pool word hashing.
Catalog dense tuples are unpacked/packed once globally and again for each
marker instance. The successor reuses only proven immutable content and
pure structural reports.

## Exact implementation boundary

Three inherited active files change:

- ascii94_contract.py: new PROFILE/producer KEY/reader KEY only.
- run_ascii94_once.py: explicit rb_store.Store import and metadata counters.
- ascii94_lanes.py: the same explicit import and per-lane metadata counters.

Four modules are new. rb_cache holds bounded immutable memo data. rb_graph
inherits the original GraphView parser, type/alias/mapping validation,
materialization and live comparison. rb_dense copies the complete original
expand_inert walk with only its loader argument/call replaced. rb_store
inherits the original producer, snapshot projection, encoding, live dense
comparison, candidate/stencil comparison, close and failure preservation.

No module is monkeypatched. Scientific parameters, 2 N2 forwards,
36 complete compose/rewards, 16 LINEARIZE, 8 VJP, 26 native commands,
3492 serializer/decoder/visible paths, 10836 Recorder calls, the single
proposal, all fees, targets, hard values and CE paths remain unchanged.
No local graph is reused to skip a candidate computation or capture.

## Every pass still audits current bytes

Before serving any pass memo hit, the successor invokes original
RetainedView.raw for every current catalog blob. This checks complete
compressed bytes/SHA, bounded decompression, EOF, no unused/unconsumed tail,
and complete raw length/SHA. Existing cached bytes additionally compare
directly equal to this fresh full read. Spare raw capacity may be warmed;
the audit does not evict a working set just to walk unrelated hashes.

Every logical entry is read in full and checked against its original pin,
including on report hits. Its actual current record supplies graph and
ordered instance tables. Full registry fingerprints and actual file tokens
bracket the pass. Tokens include dev, inode, size, mode, uid, gid, link
count, mtime and ctime. This is an extra stability check after a fresh full
SHA audit, not a stat-only replacement for hashing. Any difference, missing
file, invalid type, EOF, alias or deadline error clears all Store memos,
marks failure and propagates. Writers cannot interleave inside readback.

The trust boundary is the same source-bound, single-threaded owner and
content-addressed evidence model. This is not protection against privileged
forgery of both process memory and filesystem metadata. Hashes remain the
existing identity mechanism; no cryptographic claim is strengthened.

## Pool-word equivalence

A first _pool_value call executes all original checks and word hashing.
A later call in the same view may reuse it only for the same complete row,
same still-cached part/pool object and an unchanged readonly ndarray base
chain ending in exact immutable bytes. Shape, dtype, strides, data pointer
and all base identities are checked. Readonly flags alone are insufficient;
mutable-backed or memoryview-backed arrays use the original path. At most
the original two fragments remain referenced. Eviction and close remove
their memo entries.

The retained immutable bytes cannot change, so repeating the original
function would see the same words and return the same result. Different
rows remain different keys. Every capture still performs the original
compare_original on the current live value, including current live array
words and each candidate/stencil reuse. No prior live-value hash is trusted.

## Dense and bytes aliases

Catalog keys include encoding, count and complete raw descriptor. The first
dense value uses original load_item/key_of/unpack/pack roundtrip. Every
pass separately rechecks the current raw file. A distinct marker gets
tuple(x for x in cached_value), never tuple(existing_tuple). The original
memo, instance_nodes, cycle, mapping-key, depth, visit and container checks
are unchanged. Repeated references reuse the same marker instance; equal
content in different markers produces different tuple objects. Scalar
object identity was not part of the original typed scalar alias ABI.

Cached raw bytes can share backing, so saved-pass load_part creates a new
bytes object for each independent byte_values pool slot. Repeated node refs
still share that slot. Array nodes retain original per-node view() creation.
The live-capture load_part path remains the original method. Thus neither
bytes nor tuple content deduplication silently merges distinct typed nodes.

## Report equivalence and ordered types

Let V(G,D,S) be the original pure structural validation, materialization,
dense expansion and stencil closure, with complete graph manifest G and
ordered dense/stencil instance tables plus their exact catalog inputs D,S.
A memo is inserted only after V finishes. An identical complete key and
the current whole-byte/stability audit give the same deterministic result.
Changed/new inputs miss. Other catalog entries still receive independent
validation, even if not referenced by this graph.

Only alias-free dict/string/int/bool/None reports can enter the memo.
There is no implicit float/bytes/array/list/tuple JSON conversion. JSON is
explicitly NOT key-sorted, and every hit decodes fresh containers. Original
class-count and field insertion order are preserved. The current entry
sequence is added to a fresh report; the outer reports container is a fresh
tuple. Thus the original fixed64 page grammar, node stream, whole comparison
and unique pre-target ACK remain valid, without cross-report aliases.
Saturation declines insertion; a miss still uses full original checks.

## Final independent closure

Original Store.close still writes the complete INDEX. Original
gh_io.make_archive inventories all files, hashes every source, checks whole
ZIP SHA and every member SHA/CRC/EOF. Original independent saved-reader
modules are byte-identical and rebuild complete typed/causal relations.
They never import rb_store or trust its diagnostics.

Whole archives are not claimed byte-identical between different run/source
identities. The claim is preservation of the captured scientific values,
types, ordering, alias/reference semantics and deterministic report result
under the stated input and ownership conditions.

This is not an all-input scientific theorem, a measured acceleration, a
global optimum, a new target authorization or a new performance PASS.
Actual producer, full archive and independent reader are all still null.
