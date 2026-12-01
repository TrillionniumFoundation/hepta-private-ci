# Complete function-tree capacity — conditional source accounting

Status: DRAFT;0 compilation or execution. This supplements the prior FULL_BELLMAN_CAPACITY proof with the schedule now written in function_tree.rs. It is a source count, not measured cost or an execution admission.

## Fixed structure and work caps

The compiler starts only from the exact original initial controller. For six ticks, read budget3 and fixed delays1/2, the saved all-delay capacity proof gives at most1317 decision nodes,555 internal nodes,762 deadline nodes and1316 continuation edges. At most two continuations are legal at an internal node: WAIT and one of READ/REPAIR. The implementation checks the complete tree against these bounds.

The partial-prefix structural counters increment before their cap checks. A refusal is not a completed node, edge or query. All-success compilation and evaluation require matched attempted/returned counters, all nodes complete and edges+1=nodes.

A single Budget limits:
- exact wide operations to3,000,000 attempts;
- exact limb iterations to1,000,000,000 attempts;
- canonical signed magnitude and absolute exponent to32768;
- literal fee operations to6000 and bit visits to8,000,000;
- one compiler invocation and one root evaluation.

The literal reference also retains its own unchanged4096-bit/exponent exact workspace and original internal caps. These are refusal bounds. In particular, a wide-limb cap is not a guarantee that every admitted extreme law will finish. No wall-clock or CPU conclusion is inferred.

## Full successful exact-operation census

Materialization decodes six1089-entry transition tables, four confusion constants, six reliabilities and the failure constant. It uses3 integer constants; one failure-complement subtraction;2 exact emission formulas per symbol/tick;396 success-factor products; and6*33*33 multiply/add pairs for the shared forecast g[t].

Exactly20091 wide operation attempts return for complete materialization:

-3 constructors for0,1,2;
-1 failure decode and1 complement subtraction;
-4 confusion decodes;
-6534 transition decodes;
-12 reliability decode/complement operations;
-72 emission multiply/add operations;
-396 success-factor products;
-13068 forecast multiply/add operations.

At most1110 action recipes add one exact decode of a returned finite edge-fee word each. Their literal RN charge traces cost at most5550 scalar operations (WAIT4, READ/REPAIR5), not one trace per stochastic branch.

The root chart adds34 finite-word decodes.

For all activations:
- at most555*2178=1,208,790 operations for one33x33 transition multiply/add per internal activation;
- at most1316*66=86,856 operations for child maps (NoDue0, Failure34, Success66);
- at most1317*69=90,873 operations for the two terminal values using one33-term forecast;
- exactly3 per edge for fee*child_b, child_value-minus-fee, and action accumulation: at most3948;
- at most555*4+762*2=3744 legal-action comparisons.

The complete successful count is therefore at most1,415,446 exact wide operations including compilation, literal-fee word decodes and the one root chart decode. There is no additional old-model/feature/head/optimizer computation hidden in this census. Allocation/copying, integer limb work, source identity checks and structural loops are not counted as scalar arithmetic and still consume real CPU.

## Independent b and non-normalized transition rows

Set B=2^1024 and Krow=2^1030. Every finite stored word has magnitude<B. The original nonnegative table rows have exact sums<33B<Krow; no stochastic row-sum assumption is required.

Use M=||m||1, not a matrix-infinity bound for the augmented b row. An input with33 finite nonnegative mass coordinates has M<2^1030. A transition multiplies M by at most Krow. Reliability is in[1/2,1], so each exact emission is a convex combination of nonnegative confusion entries and remains<B even though the capsule does not certify C<=1. A successful completion adds at most one factor B; a failure adds f<=1. There are at most6 transitions and3 successes on a path.

Consequently reachable mass, the independent b and any remaining-deadline forecast are each bounded by2^10282. The forecast uses only the remaining6-t transitions; it does not append six extra transitions to an already completed path.

Each fixed strategy has at most27 terminal leaves and at most162 continuation-fee terms. The terminal functions are only0,b-2p and2p-b. Every compiled edge fee is a checked finite nonnegative binary64 word, hence<B. Thus2^11320 conservatively bounds each fixed-strategy value and each source-ordered signed partial sum. Selecting a max does not sum alternative action values.

## Exact denominator and signed width

Let D=2^1074. Every finite binary64 word is an integer divided by D. Along one path, the homogeneous mass denominator degree is bounded by

    1 + t + F + 3S,

where F,S are completed failure/success counts and F+S<=3. A remaining terminal forecast adds6-t. Thus the terminal degree is at most16.

A returned literal RN fee is itself a finite binary64 word. Once compiled it is an exact coefficient with denominator dividing D; this statement does not pretend that rounding is a polynomial in the original source coefficients. Multiplication by child_b adds at most one degree. The prior conservative degree18 bound therefore still covers all branch fees and values.

Aligning to D^18=2^19332 gives numerators strictly below2^30652. A comparison difference is below2^30653. A canonical representation only reduces these requirements. The32768-bit/exponent cap covers these semantic intermediates, including the declared aligned partial sums.

This proof applies to signed-dyadic multiply/add/shift/compare with the written schedule. It does not justify general Fraction cross-products, arbitrary reverse alpha reuse or double-counting a completed forecast. Exact integers with magnitude<2^k have bit_length<=k.

## Retention and what is still unbounded by an execution profile

The draft retains all returned branches and action values, rather than only the winning path. Distinct activations retain distinct charts. Parent-to-child chart sharing uses immutable Arc pointers; this shares bytes, not evaluated results.

The largest retained-data census is source-level and deliberately precedes any archive specification:
- compile prefix and returned Program keep separate coefficient and node snapshots;
- evaluation keeps all1317 charts,555 advanced vectors, terminal/Q values, current products/sums, branch returns and fee/action accumulations;
- a partial current child chart and root decode prefix are retained;
- scalar and structural work counters remain caller-owned on every error.

A committed DRAFT binary serializer and reader now define the512MiB whole-wire cap and the additional scalar/frame/metadata caps in RETENTION_FORMAT.md and RETENTION_CAPACITY.md. Their source has not been compiled or qualified. Peak RSS, CPU/wall completion, durable archive/file-system behavior and the ordinary owner remain unqualified. Debug printing of wide integers is not a substitute for this bounded wire contract. Nor may the prior16MiB two-control artifact limit be cited as sufficient for this full tree. Source memory sharing, cloned prefixes, transient products and the recursion stack still enter the eventual owner/storage review.

## Public qualification dependency, not a new execution authorization

The next useful comparison must bind this actual compiler, all six-tick controller fields and its new hybrid fee profile. An independent reference should enumerate finite strategies only where enumeration is bounded, or use a separately authored exact recursion with no shared compiler nodes/coefficients. It must verify complete legal Q values and lowest-ID ties, not merely root value.

The prior two public interface controls must not be rerun and relabelled as full-tree evidence. No new control cases or actual execution are authorized by this draft. Source-level inspection and a complete codec/resource plan come first; original33mass/private checkpoints remain unopened.


## Storage and target boundary

The new RETENTION_CAPACITY.md separately bounds the exact framed transcript; it does not change the1415446 mathematical-operation or5550 literal-fee upper counts. Codec parsing/copying/IO and archive work are additional future owner costs, not hidden in those counters.

The original cached Oracle._state(key) reconstructs charges0. This tree preserves actual path charge prefixes, so its finite RN fees define a different declared hybrid target even before considering exact-map versus normalized-RN differences. The structural count is reusable as an all-path upper bound, but it is not a proof that original cached-Oracle values are reproduced.
