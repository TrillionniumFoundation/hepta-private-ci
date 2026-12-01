# Exact retention capacity and work (DRAFT)

This is source-level arithmetic for one snapshot of the c4ca function tree and its returned objects. It executes neither a tree nor private arrays. Width32768 is an explicit checked cap; actual coefficients are often much smaller. This proof does not certify RSS, allocator behavior, elapsed time, final artifact persistence or the scientific result.

## Scientific count remains unchanged

The new codec invokes no operation on Dyadic beyond its read-only components. It does not call literal64 arithmetic, compile, evaluate, compare, a model, head or DP. The mathematical schedule remains materialization20091, at most1110 fee-word decodes,34 root words, and total at most1415446 wide operations plus5550 literal fee operations.

Copies, aliases, allocation, shape loops, encoding, IO and parsing have separate CodecWork/ReadWork. Those are real additional costs to be measured by a future owner, not added to mathematical primitive counts and not assigned zero CPU.

## Exact-value census

The complete source-produced snapshot is bounded as follows. A failed prefix contains no more completed entries than these bounds and has at most the same current-entry slots.

| Storage component | Maximum dyadics |
|---|---:|
| LawPrefix constants/current values, tables/emissions/factors/forecast | 7208 |
| Returned Program coefficient book, retained separately | 7164 |
| Compile-prefix and returned-Program continuation fees | 2220 |
| Root decoded words, pending chart, pending b | 69 |
| Shared-chart table, at most1318 charts times34 coordinates | 44812 |
| Advanced mass, at most555 internal activations times33 | 18315 |
| Terminal positive mass and twice-positive per activation | 2634 |
| All present legal Q values | 5061 |
| Current product and sum per activation | 2634 |
| Selected exact value per activation | 1317 |
| Four exact values per branch evaluation | 5264 |
| Actual returned initial Evaluation Q values/value | 7 |
| Total | 96705 |

LawPrefix7208 equals5 constants+4 confusion+6 reliabilities+6 complements+6534 table entries+24 emission entries+396 factors+231 forecasts+2 current values. The returned Program book7164 equals3 constants+6534+396+231. Both copies are included; no undocumented assumption of prefix/result equality reduces the bound.

The chart-table maximum is1317 activation charts plus at most one returned child chart whose activation has not yet begun or returned. Because this is an unmerged DFS tree, other branch chart references alias the corresponding activation chart. The encoder also enforces the cap; fabricated extra aliases/records can refuse.

The codec enforces the written node, continuation, edge, activation, advanced-mass, legal-Q and chart limits before constructing frame-local value trees. Each data vector is bounded; public mutability of prefixes is not used to claim authentication of arbitrary caller-modified objects.

## Wire-byte bound

A maximal dyadic token is1 tag+1 sign+4 exponent+2 limb count+1024*4 limb bytes=4104bytes. With the enforced dyadic cap100000, all scalar tokens occupy at most410400000bytes.

The independent metadata cap is64MiB=67108864bytes. It includes all non-dyadic payload bytes: strings, counts, maps/lists, booleans, integers and original capsule/root words. The exact wire adds at most8192*12 frame-header bytes and8 magic bytes.

Therefore the format-level maximum is:

410400000+67108864+98304+8=477607176bytes,

strictly below512MiB=536870912. The source-produced96705 dyadic bound leaves additional margin. The writer checks the final wire allowance before each frame header, in addition to these independent caps.

Frame-local payload cap8MiB exceeds the largest scientific array frame: one1089-scalar table needs at most1089*4104+5=4469261bytes. Other scientific frames are smaller. A node/activation never inlines a child chart: it contains its deterministic chart-table ID. No decimal big-integer string or Debug rendering is used.

## Record and metadata bounds

The maximum source frame count is5333:

8 singleton frames+31 compile-law array frames+1317 compile nodes
+25 returned-Program array frames+1317 Program nodes
+1318 charts+1317 activations.

8192 is an explicit refusal cap, not a claim that extra untyped scientific records are accepted. The reader admits only declared kind/index bounds and strictly ordered identities.

Node/controller/branch field names and static phase/error strings are bounded to256 bytes. There are at most3 history records per controller,2 continuations per node,3 outcomes per continuation and4 branches per activation. Even a conservative4KiB non-dyadic allowance for each node or activation record, for all2634 node copies plus1317 activations, is below16MiB; remaining singleton/array/chart metadata and54KiB original capsule are well below64MiB. The implementation independently checks the64MiB cap, so this estimate is not the sole enforcement.

A conservative400 value atoms per node record and256 per activation, plus chart/coefficient/metadata atoms, stays below the4000000 cap. The actual schema nesting is below16. These limits bound parser recursion and framing work but do not prove a wall budget.

## Memory and IO boundary

The writer constructs one frame payload at a time, with an8MiB cap, plus a small pointer-to-chart-ID registry. It borrows mathematical values and does not clone their full limb arrays into a second global serialization AST. The already retained scientific Prefix/Program/Evaluation memory remains additional memory.

The reader keeps a bounded raw frame and an inert decoded frame at a time. Its Vec/String/object overhead is not equal to raw byte length; RSS still requires an explicit future qualification. A consumer that retains all parsed frames is responsible for its own larger memory and archive contract.

Generic Read/Write implementations may block or perform external side effects. This source supplies no OS deadline or tree owner. Confirmed IO counts and error prefixes do not prove cleanup. The future ordinary owner must charge all encoding, fsync, hash, parsing and archive work, and must make final scientific qualification conditional on its actual result.

## Target limitation retained

The source bound is for the new complete full-prefix hybrid tree. Original cached Oracle._state(key) starts from initial state and recreates charges0; it does not retain the accumulated path charges used by this tree's literal RN fee recipes. Even if exact mass maps were later replaced with a rounded filter, that cache/charge distinction would still need a separate source-bound equivalence argument. Nothing here equates the new optimum to original cached Oracle.q or original F64 NDU.
