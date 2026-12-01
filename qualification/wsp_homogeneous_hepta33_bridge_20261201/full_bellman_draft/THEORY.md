# Full six-tick Hepta33 function tree — source DRAFT

## Status and exact claim

No command, compilation, public control, private capsule, model forward or DP has been executed for this draft. The prior two public Hepta33 controls qualified only their original source and fixtures. Neither those controls nor the later scalar RN64 static review qualify this new composition.

This library compiles a complete initial-controller tree and evaluates its six legal-action values at a separately supplied34-coordinate chart. It implements a new, precisely separated profile:

1. The full controller charge recipe is evaluated by the retained integer binary64 RN-even reference. It never replaces an accumulated charge prefix by zero. Every returned finite edge-fee word becomes an exact constant of the compiled tree.
2. Transition and emission maps, child weighting, terminal forecast, branch sums and maxima are evaluated as exact real dyadics.
3. There is no normalization of mass by an RN64 denominator, no learned H49/Q147 readout and no installed NumPy/native arithmetic claim.

The resulting finite weighted-law Bellman value is homogeneous in the input(m,b). Its relation to the original rounded filter is a separate open theorem, even if all chosen input words are authenticated. It is not the previously evaluated Python policy graph or a private replay.

## Reused and new source

The original5b84 adapter body is retained byte-for-byte in law_adapter_tree.rs. The only appended implementation admits the exact original initial controller and derives a child from this law's own legal BranchPlan plus an opaque LiteralFee. It compares all five recipe fields before copying the literal after-charge/after-elapsed words into the successor. It cannot accept an externally supplied transition or caller-constructed successor.

The unchanged source_interface::literal_fee retains the original sequence:

- after_extra = old_charges, or RN(old_charges+READ/REPAIR extra);
- after_elapsed = RN(old_elapsed+duration);
- latency_product = RN(latency_price*duration);
- after_charges = RN(after_extra+latency_product);
- edge_fee = RN(after_charges-old_charges).

Thus WAIT uses4 scalar operations; READ and REPAIR use5. They include the elapsed calculation. A nonfinite/overflowed operation refuses the complete compiler attempt. Fees are evaluated once per legal controller/action, just as the shared recipe is independent of that action's observation outcome.

The original literal64, source_interface and wide_dyadic dependencies remain distinct source pins. This draft does not modify any of the already frozen public controls.

## Initial controller and reachability

compile accepts only tick0, budget3, unbroken sensor, no pending request, empty observation history, last symbol0/reliability1/2, positive-zero elapsed and charges, no terminal flag and no submitted value. It also checks the exact original31 interior grid followed by(-1,+1).

All later controllers are derived internally. Every nonterminal continuation advances exactly one tick. READ decrements the remaining budget; WAIT and REPAIR cannot replenish it. At most3 requests therefore complete along any path. Each due completion has failure, success0 and success1; a non-due tick has one outcome.

The completion reliability is taken from the completion tick, not the source tick. Pending timing, observation source/due ticks, the append-only successful observation history, last observation, charge words and elapsed words all remain in each node. REPAIR clears the sensor-broken flag. It does not reset the physical mass, target event or history.

No arbitrary caller topology, H, Q, labels, posterior, PDI row or target winner is accepted. The embedded SourcePins are still controller-supplied identity claims; this library does not read their original files or authenticate the process boundary.

## Exact fixed-law coefficients

The stored six nonnegative33x33 tables are decoded once. At each tick, the original stored reliability r and2x2 confusion C form the exact emission pairs

    E0(y) = r*C[0,y] + (1-r)*C[1,y]
    E1(y) = (1-r)*C[0,y] + r*C[1,y].

The coordinate's sign selects E0 or E1. This is exact algebra on source words, not the original checked two-product floating reduction. The success factor is(1-f)*E_y, with the stored failure f independent of(m,b).

The terminal coefficient g[t] is shared by tick:

    g[6] = indicator(coordinate>0)
    g[t] = T[t] * g[t+1].

It is immutable coefficient sharing only. A node's actual value is never memoized across inputs.

## Actual activation and branch maps

For a node at tick t and chart z=(m,b), all33 coordinates of u=T[t]^T m are evaluated once and reused among that node's legal continuation actions. Distinct tree nodes, including equal controller descriptions, have distinct activations and charts.

The exact successor charts are:

    NoDue:   (u,b)
    Failure: (f*u,f*b)
    Success: ((1-f)*E_y*u, sum_i((1-f)*E_y[i]*u[i])).

b is an independent coordinate. No sum(m)=b condition is substituted, and branch weights are not renormalized to sum to1. A row-sum-tolerance claim about the complete original model is not supplied by the capsule adapter.

The terminal values at a nonterminal node are

    Q_STOP = 0
    Q_SUBMIT0 = b - 2*g[t]^T m
    Q_SUBMIT1 = 2*g[t]^T m - b.

Each continuation value is the exact sum of its separately optimized child values minus fee*child_b for each branch. Charging only fee*parent_b would change this weighted law and is not implemented.

The input Chart33 requires finite nonnegative mass words and finite b>0. All reachable exact child charts remain nonnegative. If b'=0, the complete child mass is also0: success has a sum of nonnegative components; failure has either f=0 or a zero parent; NoDue preserves b. The implementation does not use this fact to prune a branch. It never divides a zero chart and evaluates its finite zero-valued subtree normally.

## Why this is a full Bellman construction without enumerating policies

At a fixed controller/chart, each action's observed branch permits its own future action selection. The policy choices for distinct branches are independent decisions. Therefore a sum of separately maximized branch values is the maximum over the Cartesian product of child policies; the evaluator need not materialize that product.

The compiler instead retains one unmerged controller/action/outcome tree. The evaluator computes every legal action at every tree node. It then visits action IDs0..5 in ascending order and changes the selected action only for a strictly greater exact value. Ties preserve the lower ID.

This fixed finite tree is a max/linear-map expression. It is not yet an exported affine/ReLU weight circuit, an FP32/FP64 lowering or a global complexity claim. Replacing a max by x+ReLU(y-x) would need the already separate floating-error analysis and an actual operation schedule.

## Structural bounds

The fixed six-tick/read-budget3 source structure is the one already counted by the retained public capacity proof:

    depth levels <= [1,4,14,48,140,348,762]
    total nodes <=1317
    internal nodes <=555
    deadline nodes <=762
    edges <=1316.

The current compiler additionally refuses above these totals. Each internal controller has at most WAIT plus one of READ or REPAIR, never both. Thus there are at most1110 continuation recipes and5061 legal Q values overall.

All three terminal actions are evaluated directly and generate no child decision node. All delay choices are fixed by the admitted six public slots. No new entropy or branch-selection source is introduced.

The parent capacity evidence is private-ci6a9ceeef327bc1deb50cb0d7424607e45a235317:
qualification/wsp_fit53_four_arm_fresh_design_20261130/CAPACITY_ARITHMETIC.json,
29095 bytes/bc071174e4690ac39ec512f655db50883ecc723e6855106d84ca511f869cc592.
The diagram/counts are reused as a conditional source fact, not recomputed here.

## Prefixes and refusal

CompilePrefix retains the decoded coefficient prefixes, current coefficient product/sum, all started controller nodes/action recipes/edge links, literal fee words and the current literal fee trace. attempted child indices are distinct from completed child links.

EvaluationPrefix retains the decoded root chart, every activation's chart, returned advanced coordinates, terminal/Q values, branch child charts, child values, fee products, charged returns, action sums and selected value. The current partially formed chart and scalar accumulator remain available after a refusal. Child charts are shared immutable Arc values, not reused activations.

Caller-owned Budget retains attempted/returned exact and RN work. One compile and one root query are admitted per Budget. This is an accounting contract with a trusted caller, not a security boundary against a caller manufacturing a new budget.

The compiler and evaluator mark complete only after all nodes/edges/results and counts have closed. There is no automatic retry. No durable writer, archive codec or ordinary owner is supplied. The source neither promises that an allocation failure preserves all memory nor that its operation caps imply completion under a CPU cap.

## Required external gates before an actual source bridge

- Complete original model/public/state byte identity and the existing all-table finite/nonnegative/shape/5e-11 checks.
- A truth-free loader that never opens the top-level truth asset; current function-level independence does not certify a bootstrap process.
- Original prior and mass/chart identity, plus the exact intended event target.
- Installed source-shaped RN64 fee/filter/43-public-feature qualification and any accepted discrepancy theorem against the original normalization.
- Complete output codec/capacity, owner/failure archive and measured CPU/wall resource contract.
- An independent, predeclared finite-law Bellman reference and full legality/tie/fee/state comparison for this new compiler, before any private source execution.
- Separate FP lowering/action/NDU certificate if the exact expression is converted to real machine weights.

All authority getters remain false for original numeric identity, authenticated original input and model-quality/production adoption. The old studies, failed gates and frozen Fresh5 protocol remain unchanged.


## Explicit cached-Oracle charge distinction

The original pinned joint_task.Oracle._state(key) recreates a state from initial and does not restore accumulated path charges. In particular, charges remains0 when the cached Oracle evaluates a continuation recipe. This complete function tree instead carries each real path's retained RN elapsed and charge words through typed successors.

Consequently its scientific difference from the old cached Oracle.q is not confined to exact mass maps versus the original normalized RN filter. RN addition and subtraction at a nonzero accumulated charge can yield a different edge-fee word than the zero-prefix cache recipe. The new target is the explicitly declared full-prefix hybrid law. No cached-Oracle, original value_graph F64 value, H49 quality or physical-law identity follows from its exactness.

The independent c4ca source review is retained verbatim. Adding the bounded serializer does not extend that review to IO, parser, durable storage, resource qualification or execution.

The original cached Oracle also rebuilds elapsed with sum(duration[:tick]), whereas a real successor carries the result of successive additions. The current fee arithmetic uses latency*duration and charges; it does not use the old elapsed word. That limited independence does not justify replacing the actual elapsed coordinate in public43/represent85/H. No equality of those two elapsed routes is assumed here.
