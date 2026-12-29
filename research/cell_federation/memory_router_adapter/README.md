# Memory-to-router adapter specification

This prospective package closes the mathematical distinction between a new
version identifier and a changed ideal router function, and binds a finite
adapter design to the actual frozen-feature Memory head API.

- THEORY.md proves exact functional identity for the nondegenerate fixed
  HCSN family, gives the independent-input gain, separates same-query uniform
  comparison from changed-query fixed drives, and supplies concrete counterexamples.
- INTERFACE.md defines immutable origin records, active-relative staging,
  exact replay/alias behavior, aged-version use, and the missing authority boundary.
- PROTOCOL.json fixes exact arithmetic cases and later bridge/owner acceptance
  obligations. Its later run budget must be frozen after implementation review.
- SOURCE_BINDINGS.json pins the actual Rust/Python and independent-proof sources.

The specification preserves existing alpha=27/32, kappa=3/64, Q24 rounding,
and the H=4/H=2 budgets. It requires four real heads; zero padded output
coordinates cannot satisfy that requirement. No current frozen owner or
native artifact is edited. New source-bound arithmetic evidence, if run,
will be published separately; no Memory/Cell/HIA/native run is claimed here.

The first adapter input contract is an exact Q12 integer fixture encoding.
Connecting natural-language agent trajectories, obtaining positive semantic
utility, and coordinating production source authority remain separate tasks.
