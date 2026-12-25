# Coupled reflected network and reverse sensitivities

The complete mathematical specification and proofs are in
[TRAINABILITY.md](TRAINABILITY.md). It contains:

- fixed-grid mass, velocity and CFL invariants;
- exact phase boundary/active/age partials, with fixed C(L) normalization;
- reflected-law JVP and VJP, including FIFO and new-frame reset;
- all controller, readout and initial-deposit gradient paths;
- a computable finite-horizon Jacobian bound;
- the distinction from fixed-boundary stationary sensitivities;
- explicit nonzero Taylor truncation bounds and the precise C2 scope.

The native reverse evaluates analytic field derivatives along the computed
primal. It is not claimed to be an exact derivative of floating-point bit
patterns or a globally C2 literal finite-Taylor program.
The old layout is accepted only as an explicit numerical initializer for
this distinct profile. No old checkpoint prediction equivalence is implied.
