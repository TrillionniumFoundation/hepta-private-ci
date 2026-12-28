# R19 simultaneous Cell edit qualification — protocol v1

Frozen design: 2026-12-14. This is an exact finite qualification of the accompanying
mathematical statements, not a model benchmark, a new trajectory data set, or a
proof that a deployed network has the required interaction bounds.

## Questions and acceptance criteria

1. Does the all-context pair interaction lower bound imply the stated lower
   bound for every subset and every single-cell conditional increment?
2. Is the endpoint budget flow certificate equivalent to all induced-subgraph
   capacity inequalities on the frozen finite grid?
3. Are the three counterexamples exact: unobserved higher-order interaction,
   batch improvement without monotone sequential adoption, and disjoint writes
   with order-dependent reads?
4. Does the smooth quadratic construction attain the claimed bound, and does
   the staleness estimate hold on the frozen rational grid?

Every comparison uses Python integers or fractions.Fraction. A failed
comparison fails the qualification. No tolerances, randomized trials, model
weights, timing winner selection, or changing inputs after outcomes are used.

## Frozen finite domains

- Enumerate all 3^8 = 6,561 three-cell set functions with values in {-1,0,1}.
  Compute each b_ij as the largest negative mixed difference over **all**
  contexts excluding i,j, clipped below at zero. Check 7 nonempty subset
  bounds/function (45,927 checks) and 3*4 conditional marginal
  bounds/function (78,732 checks). These are algebra checks, not independent
  empirical observations.
- Enumerate three vertex capacities and three edge demands independently in
  {0,1/2,1}: 3^6 = 729 systems. Compare an exact residual-network max-flow
  implementation with an independent enumeration of all 7 nonempty vertex
  cuts. Verify every feasible endpoint allocation using a separate verifier.
- A bounded three-cell function V=(1+x1+x2+x3-4*x1*x2*x3)/3 has positive
  singleton gains and zero base-context pair interactions but a negative full
  gain. All eight vertex values must belong to [0,1].
- A two-cell function V(0)=0, V(1)=V(2)=3/5, V(12)=1/5 admits an endpoint
  budget certificate with b12=1 and capacities 3/5 each, but its second
  sequential increment is -2/5.
- At (x,y)=(1,1), T1 writes x=2*y and T2 writes y=2*x. The two orders must
  produce (2,4) and (4,2); same-parent frozen payloads produce (2,2).
- U(z)=1^T z - z^T H z/2 with H=[[2,1,0],[1,2,1],[0,1,2]], parent zero,
  and delta_i=e_i/4. Expected gains: g_i=3/16, b12=b23=1/16, b13=0,
  full gain=7/16, and net lower bound after cost 1/16 = 3/8. Check all
  subsets. For Gamma_j in {-1/8,0,1/8}, check all 27*3=81 staleness
  inequalities using e_i=|delta_i|*sum_j |H_ij|*|Gamma_j|.

## Execution and preservation

Publish the proof, certificate implementation, verifier, and this protocol with
SHA256 before the first qualification execution. Prefer one HeptaRuntime Colab
CPU job, account qiqian, 180 s provider wall limit; the finite validator gets at
most 90 s. If Colab is unavailable, use a separately identified HeptaRuntime
Kaggle qiqian CPU job. A provider authentication or transport failure is
retained and may be followed by a separately identified bounded local validation. It is never
recorded as a mathematical pass. No retries of uncertain execution identities.

The task has no network dependency. Preserve original stdout/stderr, result
JSON, Python/platform versions, input source hashes, elapsed wall/CPU, provider
identity/collection status, and the source freeze. Result JSON labels every
claim as finite qualification or explicit counterexample. Time spent proving,
preparing, reviewing, and transporting is not presented as model training time.

## Scope and exclusions

The theorem needs fixed-parent compatible payloads, bounds for every reachable
context, valid utility/cost units, and one joint statistical coverage event if
the inputs are estimated. The flow verifier checks supplied numbers only.
Production atomic adoption, derivation of useful large-network interaction
bounds, global risk-budget ownership, source-authorized real trajectories,
future-user gains, HIA native execution, and a foundation model remain separate
obligations. No full-system closure or speedup over backpropagation is claimed.
