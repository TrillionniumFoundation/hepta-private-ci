# Minimal exact native prototype — DRAFT, never executed

This is a separate public, two-class, one/two-tick affine/ReLU compiler. It does
not deserialize a checkpoint, read a market, change H49/Q147, or claim original
F64 execution parity. The existing `THEORY_ZH.md` remains the general supplied
own-law statement; this prototype deliberately admits a much smaller input
family. No production or provider authority follows from a public control.

## Representation and arithmetic

The three inputs are `(m0,m1,b)`, with nonnegative mass and either `b>0` or all
three coordinates zero. The compiler does not replace `b` with `m0+m1`.
Weights and activations are canonical signed-i128 rational numbers with a
strictly positive i128 denominator. Every multiplication, addition, denominator
product and comparison cross-product is checked. Cross-cancellation reduces
unnecessary growth, but an intermediate overflow still refuses even if another
algorithm could have represented the final value. No float conversion, epsilon,
rounding, saturation, or hardware F32/F64 inference is present.

The program contains only input, linear and ReLU nodes. Every reference points
backward. `max(x,y)` is emitted as three actual nodes for `x+ReLU(y-x)`; all six
action slots are retained as optional outputs. Illegal outputs remain absent.
Argmax scans legal original IDs 0..5 and changes only on strict improvement, so
STOP wins a complete tie. Action4/5 retain the original binary-submit ordering;
they are not financial option prices.

Each recursive use of a child function gets newly emitted nodes for its actual
mapped input. There is no state-key or function-key activation cache. Full
controller states retain tick, remaining budget, broken, pending source/due,
elapsed, complete charge prefix and observation history. Edge fees are formed
as the exact difference of the retained after/before charges. The complete
state and map are recorded on each expanded edge. This does not claim to
reproduce F64 charge-difference rounding; these public fixtures use exact
rational charges.

READ installs a pending request; it observes only after the physical transition
on the actual due tick. A failure clears pending and breaks only the sensor.
REPAIR changes broken and charges, then applies the same physical transition
as WAIT. Terminal rows pull the positive mask back from the declared deadline;
early submission is not scored from the current sign. Fee subtraction uses
the branch's actual `b_o`, including when branch weights sum to something
other than one.

## Independent reference and predeclared census

`src/reference.rs` is test-only and does not call the compiler's masks,
successor/map builder, pullback, emitted nodes or ReLU evaluator. It enumerates
all deterministic policy trees, including choices on zero-weight branches. It
then evaluates each tree with an explicit normalized Bayes posterior and
separate branch weights; zero-weight branches skip division/evaluation. It
shares only the declared Model constants, the Rat primitive, and record types.
This is algorithmic independence, not an independent implementation of integer
arithmetic. Hand-derived exact values add a separate small oracle.

Two public laws are fixed before execution:

1. One tick, `T=e=[[3/4,1/4],[1/4,3/4]]`, failure1/4, READ delay1,
   read cost1/16, per-tick latency1/32, repair cost1/8, initial budget1.
   All 33 policy trees are retained. At positive priors `0,1/4,1/2,3/4,1`,
   the expected optimal values are `1/2,11/32,9/32,11/32,1/2`, with actions
   `4,2,2,2,5`. A sixth query `(m0,m1,b)=(1,1,2)` has value9/16 and checks
   every Q's homogeneity. A seventh all-zero query checks the defined cone
   origin and lowest-index tie. There are 198 full reference policy evaluations.
2. Two ticks, `T0=diag(1,1/2)`, `T1=swap`, both emissions identity,
   failure0, both READ delays2, the same fees and budget. There are 39 policy
   trees, with the zero-failure branch's choices still counted. The priors
   `0,1/2,1` have optimal values `1,81/128,1`, actions `5,2,4`. The middle
   READ first maps `(1/2,1/2,1)` to `(1/2,1/4,1)`, observes nothing at tick1,
   and completes at tick2. The value is `3/4-(1/32)(3/4)-3/32=81/128`.
   Replacing the no-due last coordinate with the mass sum would be incorrect.
   A separately compiled full state under this same law starts broken with
   charge prefix7/13. Its 18 policy trees are evaluated once at the middle
   prior. REPAIR Q=-5/32, retains the physical mass transition, and STOP wins.
   There are 135 full reference policy evaluations in this control.

In total: two laws, three successful compiled programs, 11 successful circuit
queries, and 333 complete deterministic-policy evaluations. These are tiny
public mechanism computations, not zero scientific work or Hepta forwards.
No random draws, learned-weight edits, optimizer, GPU, or private data occur.

The second control has exactly five intentional refusals: checked multiplication
overflow, compile-work exhaustion with a retained two-node prefix, forward-work
exhaustion with a retained one-node prefix, a negative map, and a non-cone point.
These are subcases of the two declared tests, not additional empirical studies.

## Failure and cost accounting

Work counts record attempted operations before failure. Compilers and traces
are single-attempt objects. Their partial successful nodes/activations remain
available after refusal; completion is set only after the last fallible step.
The successful program bounds are 4096 nodes and 128 expanded sites; reference
policy products and root plans have a 512-item cap. Counts of rational
operations, compiler nodes, forward nodes, policy construction/evaluation and
zero-weight skips are retained separately. Constructor/formatting/I/O cost is
included in observed process time, not mislabeled as a rational operation.

Each control creates its own output directory exclusively and writes complete
fixtures, emitted parameters, all query activations, every reference policy
value and counter snapshots before checking equality. A failed assertion does
not delete the prefix. The official envelope must retain raw compiler/test logs,
the exact test ELF, source and protocol bytes, complete wall/CPU observations,
and any failure. No retry or additional fixture is authorized by this DRAFT.

The original 63d573e theory and peer review remain unchanged. The two test
functions have not been compiled or executed. Expected values are derivations,
not reported successful control results. Official formatting, compilation and
the unique two-control invocation require a reviewed frozen execution protocol.
