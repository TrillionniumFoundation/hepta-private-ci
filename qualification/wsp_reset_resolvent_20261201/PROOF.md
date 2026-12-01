# Discounted reset component certificates

This qualification studies the **fixed physical continuation component**, not a
learned six-tick policy's NDU return. The pinned HeptaRuntime source computes
`M = 0.3 I - G` in F64 and then a Gaussian solve. We certify the exact real
linear system defined by those stored F64 coefficient words. Generator row sums
are not assumed exactly zero, and the discount is never removed.

## Positive inverse without a normalization assumption

Let M have positive diagonal and nonpositive off-diagonal. Supply a positive
vector w. The verifier computes outward intervals for e = M w and requires
every lower endpoint to be strictly positive. Put D = diag(M), and
P = I - D^-1 M. Then P is nonnegative and

    P w = w - D^-1 e < w.

Its weighted sup-norm is below one, so M is nonsingular and
`M^-1 = (I-P)^-1 D^-1` is entrywise nonnegative. This holds for the
captured coefficients even if their generator sums have roundoff. An
undiscounted conservative reset class has no such certificate; a singular
closed class must be refused. An unused state with diagonal 0.3 is harmless.

## Residual enclosure

For an arbitrary finite approximation x of M^-1 r, define residual s=r-Mx.
Choose nonnegative c_minus and c_plus so that

    -c_minus e <= s <= c_plus e.

The implementation uses outward residual bounds and the strictly positive
lower bounds on e, rounding each ratio upward. Positivity of M^-1 yields

    x-c_minus w <= M^-1 r <= x+c_plus w.

The approximate solver is not trusted. Artificially perturbed solutions use
the same proof. For a diagonal-only row, direct scalar interval division is
intersected with this enclosure, retaining exact zero at the unused state.

## Coupled change in value

For two systems M0 V0=r0 and M1 V1=r1, the exact identity is

    M1 (V1-V0) = (r1-r0) + (M0-M1) V0.

The right-hand side A is bounded using the already verified V0 enclosure and
coefficient differences with exact equal-word cancellation. Applying the
residual enclosure to M1 and A gives a coupled Delta interval. It is
intersected with the independent interval V1-V0. A negative component of A
does not imply a negative final Delta; reset and continuation can compensate.
If every lower bound of A is nonnegative, inverse positivity additionally
proves Delta >= 0. This is a separate theorem, not an unexplained numeric
clamp. Equal complete systems have exactly zero Delta.

## Interpretation and boundaries

The source SmallHCSN has six active bins, three refractory stages, and an
unused tenth slot. The full-reset generator and killed first-hit generator
are different operators; repeated event counts are not first-hit probabilities.
This certificate covers the full-reset **discounted reward resolvent** only.
It does not certify the Padé matrix exponential, QVI root error, first-hit
features, or actual market transition probabilities. The coefficient builder
retains the source's fixed discount, reset deposit, refractory rate, reward,
and event cost arithmetic. Native QVI inputs are reported as the resulting
finite parameters, rather than asserting an exact transcendental QVI solve.

Active-bin indices are relative to the boundary. Two different boundaries
therefore do not name the same physical states. The native physical comparison
refuses unequal boundary words: a separate coordinate transport and moving
boundary event/cost proof would be required. Source-QVI fixtures are qualified
individually as identical-system pairs; changes that move their QVI boundary
are explicit refusal controls. Abstract matrix controls have only the shared
index-space semantics declared by their fixture, without physical provenance.

HeptaRuntime refreshes this component at ticks 0, 2, and 4 based on network
drive and uses the frozen component at tick 5. Its final two choices are a
readout contrast assessed by labels/MSE. Therefore even an all-state
component improvement is not a proof of end-to-end closed-loop NDU
improvement. No model admission, rollback ownership, or checkpoint semantics
is inferred by this standalone verifier. The separate native MCP protocol
remains responsible for the real checkpoint edit/restore lifecycle.

## Scientific use

The cases are source-based synthetic operator qualification and explicit
counterexamples, not new trading worlds or trained checkpoints. Exact
Fraction Gaussian elimination is independent of the native floating solver.
Every emitted interval is checked with zero tolerance against exact point
coefficient solutions. Failed parses/properness checks must not create an
output. Floating gradual underflow is checked by bit patterns before work.

The positive-potential argument is a finite-dimensional instance of weighted
sup-norm contraction theory; see Bertsekas, *Weighted Sup-Norm Contractions
in Dynamic Programming: A Review and Some New Applications* (MIT LIDS-2884,
May 2012), https://www.mit.edu/~dimitrib/Weighted_Contractions.pdf.
