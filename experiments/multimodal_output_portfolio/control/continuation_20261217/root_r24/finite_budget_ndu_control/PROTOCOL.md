# Finite-budget recursive NDU and finite-jump clock scheme: fixed verification specification

New mathematical supplement only. It changes no J1/J2/J3/J4/R1/R2 registration, objective, source or result. Computation is exact-rational JavaScript: no H, model, Python, native compiler or ref action.

## Existing definitions

Assessment496220f29ebef58f818ae9a0331ce38c8f664295 defines h(u)=9u/8+u^3/64, kappa=1/4, the actual [0,1] domain, exact conditional public-history grouping, child and root inverses, and final equal-weight mean over eight roots. J1 core7df2baa1e8daac7fb930845b40462c78b96fcb2e defines a proposal-only gradient, held feedback and zero encoder VJP. Registration83e41bebd397a4d3aa1c1728eee3d87ff7e3cccd freezes those roles. Jump supplement003962027b1363b8af4eeee3951b280e409f0b4f retains whole squared reset-value jumps and predictable-reset boundaries.

## New claims to prove

1. A finite decision graph with strictly decreasing continuation budget, values in[0,1], finite actions, sufficient public Markov state and rectangular successor policies admits Bellman recursion under h^-1(mean-variance/4). This does not justify independent maximization within an arbitrary shared-theta neural class.
2. The local operator is monotone and 8/9-Lipschitz in continuation sup norm. Exact rational inverse enclosures propagate soundly; inverse grid spacing tau gives each endpoint error<=tau per level and full interval width<=18*tau*(1-(8/9)^B), with exact terminal boundary. A single exact RHS still has one-grid-spacing inverse width.
3. A separate continuous-clock family uses h_Delta(u)=u+Delta*(u/8+u^3/64), P_Delta=I+Delta Q. The finite action sets and Q are fixed independently of the unknown value, autonomous, with off-diagonal q>=0, row sums0, exit<=Lambda, Delta*Lambda<=1. Prove cube invariance, monotonicity and consistency with F_i(v)=max_a[(Q^a v)_i-Gamma_i^a(v)/4-g(v_i)].
4. M=5Lambda/4+9/64, L=3Lambda+11/64 and C=Lambda^2/4+(11/64)M give local scheme defect<=C Delta^2 and finite-horizon O(Delta) error to the unique finite-dimensional ODE. No spatial PDE, unbounded jump activity, arbitrary impulses, native rounding or neural reachability is claimed.
5. Derive complete local value/probability derivatives and reverse accumulation of the global mean objective into a trainable encoder. Hard codecs and frozen feedback do not become an exact unbiased gradient by this proof.

## Frozen finite checks

Only exact F/plus/minus/times/over/cmp/abs/pair from helper73f1a54100fbd54d31e521007cb88a7853704537. No Math.exp, random search or scientific solver.

- Inverses use fixed80-bit dyadic bisection, verifying both polynomial endpoints.
- Domain, order and local derivatives: two values in{0,1/4,1/2,3/4,1}, probabilities{0,1/4,1/2,3/4,1}, every ordered single-coordinate grid increase.
- Finite budget example: two states, raw terminal utilities(1/4,3/4), two decision levels. STOP terminates with current raw utility; JUMP consumes one level, state0 transitions with probabilities(1/4,3/4), state1 with(1/2,1/2). Each decision including STOP uses fixed h; budget0 is the raw boundary. No no-op-invariance or monotonic value-in-budget claim.
- Enumerate all16 time/state feedback policies and all4 open-loop two-level policies; compare complete interval values to Bellman and certify any strict feedback gap by disjoint endpoints.

- Q0=[[-1,1],[1/2,-1/2]], Q1=[[-1/2,1/2],[1,-1]], both exit<=1. Check all25 grid vectors, both controls, both rows, and Delta in{1,1/2,1/4,1/16}: stochasticity, exact variance identity and uniform consistency bound.
- Q=0, initial1/2, T=1: compare fixed-h repeats and h_Delta at n in{1,2,4,8,16,32}. Bound exact ODE solution sqrt(8/(33 exp(1/4)-1)) with a24-term rational Taylor enclosure and80-bit square-root bounds; compare to the proved global error.
- Counterexamples: order outside the allowed interval; mean-over-roots versus an extra root NDU; conditional preference versus flat terminal mean-variance; common/aliased policy versus independently controlled states; fixed-h no-event time-refinement collapse.
- Gradient fixture p=(1/2,1/2), values(227/512,355/512) has h(U)=289/512, U=1/2. Parameter t changes p1 by+t, p0 by-t and values by(+t,-2t). Check exact dual-number differential and implicit gradient; independently bound a centered difference at t=2^-20. This is mathematical, not an encoder call.

The proof supplies general theorems; finite checks expose specific implementation and preference errors. All input pins/results remain immutable.

## Width-certificate correction before final run
The first exact finite-budget run rejected the earlier one-sided width formula. For a nontrivial child interval, independently rounded lower and upper inverse endpoints contribute up to two grid spacings to total width. This version corrects that coefficient; the original rejected source/protocol are retained. No kernel, utility, action menu, grid, budget, or scientific registration changed.
