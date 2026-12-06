# A structural ceiling for the retained shortest-path minorization

This is a mathematical deduction made after the completed fixed-table interval run. It uses no new model evaluations, fitted parameters, input episodes or holdout data. It leaves the original source, precision, twelve decisions and all negative evidence unchanged.

## 1. Precise scope

There are 26 active birth/death grid positions. The retained construction defines a positive uniform lower bound r on every active adjacent up/down rate, an upper bound Lambda on every column's total exit rate (including killing where present), h>0, and

theta = h r / (1+h Lambda),
c = theta^25 / (1+h Lambda),
epsilon = min(1/2, c, 26 c²).

Each interior active grid column has both an up and a down edge. Both rates are at least r, hence every valid Lambda satisfies Lambda >= 2r. This statement still holds when r is deliberately underestimated and Lambda deliberately overestimated by rigorous numerical enclosures.

The claim below only concerns this particular scalar lower-bound construction. It is not an upper bound on actual mixing and does not limit other kernel, norm, coupling or reachability proofs.

## 2. Universal algebraic ceiling

Let x=hr>0. Then

c = (hr)^25 / (1+h Lambda)^26
  <= x^25 / (1+2x)^26 = f(x).

For x>0,

f'(x)/f(x) = 25/x - 52/(1+2x)
            = (25-2x) / (x(1+2x)).

Thus f increases until x=25/2 and decreases thereafter, with zero limits at x=0 and x tending to infinity. Its global maximum is

c_max = 25^25 / (2^25 * 26^26).

Consequently every enclosure using the retained construction satisfies

epsilon <= 26 c_max²
        = 25^50 / (2^50 * 26^51).

A simple exact comparison avoids decimal logarithms:

25^50 / (2^50 * 26^51)
  = (25/26)^50 / (2^50 * 26)
  < 1 / (2^50 * 16)
  = 2^-54.

For intuition only, the sharper rational ceiling has binary logarithm about -57.5. The exact rational expression and the strict bound 2^-54 are the proof statements.

This ceiling holds even if exponential enclosures were exact and the drive interval were arbitrarily tightened. Such improvements can increase r or decrease Lambda only while preserving Lambda>=2r. Merely refining those quantities cannot exceed the ceiling.

## 3. Consequence for the already retained matrices

The run separately computes exact nonnegative feedback coefficients C and

g(d) = 2 beta d + beta² d²,
d = max_i C_ii.

Every one of the six distinct stored matrices has an exact diagonal witness g(d)>1/100. Their rounded values range from about 0.01651927 to 0.04451129; the two parent families repeat the same C within each seed.

The bound 1/100 > 2^-54 then implies

g(d) > epsilon

for every possible tightening of r/Lambda that continues to use the same shortest-path construction and unchanged beta/C.

Since C>=0,

(M2)_ii = 1-epsilon + 2 beta C_ii + beta² (C²)_ii
        >= 1-epsilon + 2 beta C_ii + beta² C_ii².

Choosing a cell attaining d gives a diagonal entry greater than 1. A nonnegative matrix has spectral radius at least each diagonal entry, so this M2 cannot admit a strict positive-vector contraction certificate. In the actual retained graph C is lower triangular, giving the stronger exact identity rho(M2)=1-epsilon+2 beta d+beta²d²; triangularity is not needed for the preceding rejection.

This conclusion is about the comparison matrix. It must not be restated as an instability proof for the original HCSN dynamics. The true transition mixing can be far stronger than its minimum-over-all-shortest-path lower bound, and signed feedback can cancel terms discarded by a nonnegative comparison.

## 4. Which changes could matter

Keeping signed self-feedback is a materially different bound. On the zero-mass tangent space, the actual real-reference self Jacobian has the form

J_ii = A(u_i) + phi'(raw_i) [A'(u_i) s_i] (F w_ii)^T.

The source-to-sink edges may be bounded separately. With the retained triangular graph, uniform strict contraction of each diagonal self block can be combined with finite feedforward gains by choosing positive inter-cell weights. This is a conditional route, not a certificate already computed here.

Ordinary one-step total variation cannot solve the full-state problem: the two refractory age coordinates have identical message features. Their difference cancels the rank-one feedback term, while the original update sends one to the reset distribution and the other to an age coordinate with disjoint support. Their total variation distance therefore remains unchanged for that step. Any proposed strict one-step TV claim must address this exact counterexample.

A block Jacobian, weighted Wasserstein distance, or another common norm can potentially treat the age phase differently. A tighter reachable domain must be proved forward invariant from declared initial conditions under the complete allowed input domain; selecting a tube from observed fresh trajectories is not such a proof. A theorem restricted to one initialization must be labelled separately from a theorem for arbitrary valid initial states.

The actual FP32 mass-drift and arithmetic-residual conditions remain separate. A real-reference bound on the zero-mass tangent space does not automatically absorb numerical errors with nonzero total mass. Synchronous block conditions likewise do not silently establish arbitrary asynchronous fairness/delay guarantees.

No new certificate, optimized metric or reachable tube is claimed by this note.
