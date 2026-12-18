# Read-only mathematical review

The sibling native-bridge agent reviewed `witness.py` and the frozen
`PROTOCOL.md` without executing the matrix experiment or changing files.
The reviewed implementation is SHA-256
`d7b812fe87a8a51c919f8a3da908639f35eb528563d23ab5037171b4c5d73417`.
The protocol is SHA-256
`e1a8eafbd89cba7813649fc3fd39b0bf1e374b0784af79f8c9c5cb0529a33514`.

The reviewer confirmed these finite implications:

- The row bound sums every mixed Q row and simultaneously bounds all true
  residual columns.
- Two strict residual bounds imply every integer error entry is smaller in
  absolute value than 2^56 < p. Any nonzero integer error remains nonzero over
  F_p, so its rank is at least one and two fresh independent vectors give the
  conditional bound p^-2.
- In the implemented main path, `prepare` checks source/candidate hashes,
  independent true range, claimed range and exact column norms before sealing;
  the commitment is saved before fresh random sampling.
- Placeholder owner fields, retained-vector controls and the all-attempts
  union-bound requirement remain explicit.

The review identified an interface limitation, now explained in the README:
`check_sealed` is a replay primitive, not a separately authenticated receiving
endpoint. It does not re-run `prepare`. The current main path supplies a
locally prepared object; a future receiving API must enforce that trusted path
or repeat its preconditions. Caller-supplied sealed bytes and their matching
caller-supplied digest do not establish them.

The reviewer also checked the single-entry discrepancy control's rare-event
behavior. If both relevant challenge coordinates are zero, that wrong claim
can pass with probability p^-2. The main path saves the result and then reports
failure instead of retrying for a favorable fixture. This happened neither in
the retained honest checks nor in the recorded discrepancy control.

This memo records a source review. It is not another executed experiment,
native backend proof, fresh randomness receipt or owner authentication.
