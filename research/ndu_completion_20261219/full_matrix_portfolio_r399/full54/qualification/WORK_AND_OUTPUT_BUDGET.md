# Fixed32 work, output and physical-run budget — SOURCE_ONLY

This budget applies to the complete fixed32 menu in qualify_full_grid.py, including all nineteen intended refusals and their retained prefixes. It is not a promise that a run must complete. No candidate or reference has been imported or executed to obtain these bounds.

## 1. Scientific work is finite and separate from wall time

The original Work bounds remain 256 result bits and8192 checked operations per object. The fixed menu retains48 Work objects and accounts for exactly2846 checked operations if all fixed cases complete as intended:
full-grid224 + scalar-grid501 + application1390 + conditional-bound731.

There are89 complete scalar-grid points plus the two inspected points of the q48 refusal. The candidate integer loops require at most89*48+96=4368 iterations. The helper independently uses362 integer-power evaluations (four per complete point, four for the completed partial point and two for the refused point), with exponent no greater than48. It never calls a candidate's cap builder, Work, grid, bound, square root, isqrt, log, exp or H.

The complete helper has21 reference rows. Normal support/error arrays have at most54 coordinates, symmetric matrices at most8*8 entries, and no history dynamic program or physical sample array is allocated. Count65536 is a declared statistical denominator, not a request to collect65536 samples.

These operation counts do not equal total CPU instructions. Fraction construction, gcd reduction, independent arithmetic, dataclass conversion, checks and JSON encoding are additional bounded work. A CPU/AS limit remains an external execution limit, not an analytical completion guarantee.

## 2. Value and prefix sizes

The complete fixed inputs consist of dyadic/small rational values, one alpha54/2^65, one input2^256-1, and one reciprocal of2^255-19. Normal result Fractions are far below256 bits. The intended late errors record maximum_fraction_bits=257 and510 as integer diagnostics; the rejected rational result is not smuggled into a successful return.

All independent integer powers have exponent<=48. The simple bounds65^48<2^336 and24^48<2^240, together with the fixed allocation denominators, bound their retained integers. They are serialized as ordinary exact integers, with no float conversion. Fractions use the physical owner's exact numerator_hex/denominator_hex encoding.

The original input and returned dataclass trees are finite, and the recursive plain conversion preserves every defined field. Dataclass prepared_result records are included, not discarded to make a cap fit. Unknown input floats are retained as type/repr-only observations with accepted_numeric_value=false.

## 3. Static output accounting

For JSON accounting, a charged slot is a scalar value (including its dictionary key, if any), a Fraction wire value, or a list/dict container. Container punctuation and separators are charged to that slot. A conservative structural enumeration of the frozen loops gives the following ceilings:

| Retained family | Charged slots |
| --- | ---: |
|32 public rows, all raw inputs/returns,48 nested Work journals and all prepared results|21000|
|21 independent references, all matrix/coordinate/point rows and reference results|14000|
|At most1100 checks, including complete actual/expected arrays and point witnesses|20000|
|Top-level counters, effect-scope rows, first/secondary error envelope|1000|
|Total|56000|

The public-row allowance is formed from fewer than2000 slots for direct grid calls, fewer than15000 for twelve applications including all nested rechecks and four complete FullErrorBox returns, and fewer than4000 for thirteen conditional-bound calls. These sub-bounds sum to21000 and retain both successful and failed branches.

The reference allowance covers nine complete grids, the partial-grid reference, four coordinate-by-coordinate error boxes, six full symmetric coefficient checks and the two-action error example. The checks allowance includes per-point q type/sufficiency/minimality/result checks, saved-point arrays,48*6 Work effect checks, every exact refusal/prefix and all complete hand expectations. No successful case journal is stored a second time as an opaque preformatted full-report string.

Ordinary slots occupy at most128 bytes under the fixed canonical JSON encoding. An additional256KiB reserve covers wide exact Fraction/integer observations and the small fixed set of longer scope/error strings; this is not used to omit fields. Thus the fixed qualification report is bounded by
56000*128 +262144 =7430144 bytes.

Allow a further512KiB for the already-reviewed normal owner envelope: source/interpreter before/use/after pins, fixed environment facts, invocation/exit/error records and summary. This reserve assumes bounded identifiers/paths (at most4096 bytes each) and no embedding of whole source text or a duplicate whole report in that envelope. A physical owner must confirm this interface when adapting its source-only wrapper.

The combined RESULT ceiling is
7430144 +524288 =7954432 bytes <8388608 bytes (8MiB).
The434176-byte remainder is additional slack, not authorization to enlarge the fixed tree. Unexpected execution/serialization failure must retain the available prefix and original streams; the bound is not a guarantee of a successful complete RESULT after arbitrary memory or storage failure.

## 4. Memory and files are separate limits

The bound above is serialized output size, not Python RSS. The candidate report and its plain-converted copy can coexist briefly. A256MiB address-space ceiling is a proposed external bound, not a proof that every interpreter/environment fits. No unbounded input file, token bank or whole model is loaded by this fixed menu.

The five source modules total less than1MiB. A physical owner should retain complete stdout/stderr separately and enforce create-only result persistence, exact writes, file/parent fsync, first/secondary error separation, source/interpreter identities, a distinct run identity, a256MiB free-space floor and bounded child cleanup, as in the earlier reviewed owner lifecycle.

A suitable proposed envelope is single CPU, nice15, CPU10/15 seconds, AS256MiB, RESULT8MiB, FD64, CORE0, worker wall30 seconds, parent45 seconds plus a bounded cleanup window. These values are proposals for root's new physical freeze; no owner/request is executed by this source packet.

## 5. Acceptance scope

A future actual PASS would establish only the declared finite numerical cases and retained failure prefixes. It would not establish the latent filtration, statistical bias premises, joint-law witness, real event costs, encoder calibration, physical portfolio feasibility, policy deployment or a global training optimum. Those flags remain false in the source and every result.
