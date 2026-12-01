# First-hit information, readout weights and a finite decision optimum

## Scope and execution identity

This is a new manufactured CTMC mechanism. It is not a repair to a current Hepta checkpoint, not an edit of the existing 85-dimensional input or 49-dimensional head, and not a fresh-world efficacy claim. The prior Python case and its SciPy/original-kernel reconciliation remain NOT_RUN. This Rust implementation performs exact rational filter/oracle arithmetic only. It does not run that numerical comparison or the old 2880-case event-semantics study.

The scientific Rust code uses only std and checked i128 rational arithmetic. Every rational is canonical with a positive denominator. Addition, multiplication, subtraction, negation, division and comparison reject intermediate overflow; zero denominators and the i128 minimum magnitude are refused. Refusal is not an approximate answer. The fixed fixture is small, but the implementation does not rely on wrapping integers. The compiler enables overflow checks for counters and indexing arithmetic as well. Scientific numerical decisions never use floating point.

## Event augmentation

Let Q be a conservative row generator on S and A the event set. With U=S\A, retain the unhit states U and a complete hit copy of S. The generator is

    G = [[Q_UU, R], [0, Q]],
    R[u,s] = Q[u,s] if s is in A, and 0 otherwise.

The original diagonal remains in Q_UU. A jump into A transfers mass into the hit copy. Subsequent physical dynamics, including returns or resets, continue under Q in that copy. Initial mass already in A starts in the hit copy. An observation likelihood on a physical state multiplies both copies of that state, followed by one normalization over the full joint mass. The event probability is the sum of hit-layer mass.

The Rust module implements the fixed two-state specialization, with event state1, in order [unhit0,hit0,hit1]. Its public lift function accepts a validated two-state row generator, but its closed transition function admits only the frozen exp(-s)=1/2 case and the caller fixes Q explicitly. No general matrix-exponential routine is claimed.

## Frozen public CTMC and independent atom law

Let

    Q = [[-1,1],[1,-1]], X0=0, s=log(2), t=2s,
    Y = 1{state1 has ever been visited by t}.

A perfect terminal observation Xt is free. At time0, before either observation, choose SKIP or pay c for a perfect Xs observation. The terminal action YES or NO earns +1 when correct about Y and -1 otherwise. The only two tested costs are c=1/8 and c=1/4.

The physical transition over s has diagonal 5/8 and off-diagonal 3/8. Independently of the event filter, ordinary CTMC history products give P(Xs=i,Xt=j)=P0i(s)Pij(s). No hit from X0=0 means no 0-to-1 jump during the entire interval, with probability exp(-t)=1/4; all this mass belongs to history00. Therefore:

| observed history | unhit mass | hit mass | total |
| --- | ---: | ---: | ---: |
| 00 | 16/64 | 9/64 | 25/64 |
| 01 | 0 | 15/64 | 15/64 |
| 10 | 0 | 9/64 | 9/64 |
| 11 | 0 | 15/64 | 15/64 |

The independent_oracle module imports only checked rational arithmetic. It never imports or reads the joint filter. Its event/history atoms are compared against separately computed filter atoms before any attainment claim.

## Joint filter and representational alias

For the three-component schema, the generator and transition are

    G = [[-1,0,1],[0,-1,1],[0,1,-1]],
    J(s) = [[1/2,1/8,3/8],[0,5/8,3/8],[0,3/8,5/8]].

Propagating and conditioning the joint mass produces P(Y=1|00)=9/25 and P(Y=1|10)=1. Both histories have the same physical current-state marginal [1,0]. If Xs is discarded, the terminal posterior is P(Y=1|Xt=0)=9/17, while Xt=1 implies Y=1.

Thus the current-state summary cannot recover the required conditional event posterior on these histories. This is an information limitation for this explicitly defined representation, not a small-radius limitation, a linear-head-only limitation, or evidence that the current real H49 has this alias. The old 33-state physical filter may be sufficient for its original endpoint target; changing the target to ever-hit changes what must be retained.

## Three fixed arms

The endpoint arm uses head (-1,+1) on the physical current-state one-hot. The collapsed-readout edit uses (+1,+1), hence always YES. The joint event arm uses (-1,+1,+1) on the normalized three-component event mass. YES is selected only for a strictly positive score; a score of zero selects NO.

With no early observation, all three receive only Xt. With READ, the first two still retain only the current physical marginal; the third retains the event filter conditioned on both observations. This information restriction is part of the declared ablation, not an implementation omission hidden from the report.

| arm | gross SKIP value | gross READ value |
| --- | ---: | ---: |
| endpoint readout | 7/16 | 7/16 |
| collapsed readout edit | 1/2 | 1/2 |
| joint event linear | 1/2 | 23/32 |

Each arm then compares its two declared net values. READ pays c once. Ties select SKIP. At c=1/8 the joint arm selects READ with 19/32, above the collapsed upper bound1/2 by 3/32. At c=1/4 it selects SKIP with1/2; forced READ would give15/32. The analytic threshold is c<7/32, with SKIP at equality. Only the two frozen costs are enumerated; there is no cost sweep or parameter adjustment.

## Independent complete policy enumeration

SKIP has two possible terminal observations and therefore four deterministic binary maps. READ has four observation histories and therefore sixteen maps. At each fixed cost, the independent oracle evaluates all twenty policies directly under its ordinary-transition/no-jump atom law. Both costs give forty exact expected values.

Enumeration order is SKIP before READ, then lexicographic NO before YES; the first maximizer is retained. All forty records and gap-free progress ordinals are retained. The joint arm must equal this complete information-policy optimum at both costs. The best SKIP map provides the collapsed information bound; paying for an observation that is discarded cannot improve that information set. Randomized policies are convex mixtures and cannot exceed the deterministic maximum.

The enumeration is new scientific optimization by finite search, explicitly charged. It is not described as zero optimization merely because no neural gradients, QP, or iterative optimizer is used.

## General information bound (theory, not an extra experiment)

For a retained observation history H, let m(H)=2P(Y=1|H)-1. If a representation Z=f(H) is all a terminal decision can use, then any network, regardless of depth or weights, and any randomized decision rule has maximum binary +/-1 value

    V_Z = E | E[m(H)|Z] |.

The corresponding full retained-history optimum is V_H=E|m(H)|. Conditional Jensen or the triangle inequality gives V_H-V_Z>=0. The gap is strictly positive when, on a positive-probability set of Z values, the conditional distribution of m has positive probability on both strictly positive and strictly negative values. Merely having nonzero m is not sufficient for strictness.

For Xt=0, history00 contributes weighted m=-7/64 and history10 contributes +9/64. The information loss is

    (7+9-|(-7)+9|)/64 = 7/32.

For Xt=1 it is zero. Hence 23/32-1/2=7/32. Here full history means the retained observation pair (Xs,Xt), not observation of the entire continuous CTMC path.

## Reset semantics

The CTMC itself can return from state1 to state0. A hit-layer initial state propagated over s yields (0,3/8,5/8), so the event remains certain despite physical returns. A separately defined instantaneous physical reset to0 maps (unhit0,hit0,hit1) to (unhit0,hit0+hit1,0) and preserves the event mass.

The fixture also defines an instantaneous sensor-only repair that clears a broken flag and leaves the joint event vector untouched. This is not an invocation or faithful reproduction of the original Hepta REPAIR action, which can advance time and alter subsequent observations, charges or legal actions. A new observation may also lower a conditional event posterior; persistence concerns the latent ever-hit flag, not monotonicity of all conditional posterior values.

Only an explicitly new episode restarts the event definition. An episode beginning at physical0 has unhit mass1; an episode beginning at physical1 has hit mass1. Clearing every flag unconditionally at episode start would be wrong for initial event membership.

## Computational and evidence boundaries

The fixed Rust work consists of one independent atom law, five joint predictions, eight observation updates, eighteen public linear head calls, six gross expectations, twelve cost-option values, forty independent policy expectations, one explicit physical reset and one sensor-only repair. Rational primitive operations are not individually counted; all of their runtime belongs to the measured body.

There is one compiler-identity observation, one rustc compilation, and one mechanism invocation. Compiler and mechanism CPU/wall measurements are separate and inclusive of their reaped process descendants. The compiler may invoke its normal linker; the Rust mechanism itself contains no subprocess, thread, network or file-input call. Previous no-spawn science controls do not certify the compiler. The actual new build must establish its own complete reaping/ECHILD and source/binary identity gates.

The existing owner helper is reused unchanged as collection machinery. Unknown cleanup prevents archive traversal and scientific qualification. The outer CI owner and the external wait have separate measurements; nested CPU is never summed. Output failure prefixes remain evidence and are not retried.

No original model, hidden arrays, H, world graphs, fresh world, broker or training service is consumed. No current-checkpoint alias, empirical improvement, global financial optimum, production adoption, or existing Runtime operation support is claimed. A future real event-aware implementation would require a separately specified representation/state/algorithm change and new validation; it cannot be presented as these fixed public weights being compatible with the old 85/H49 checkpoint.
