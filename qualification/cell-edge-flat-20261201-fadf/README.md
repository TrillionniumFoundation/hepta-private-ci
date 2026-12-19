# Independent feature-matched Cell flat controls

This stage adds two authored numerical controls to the previously qualified
257-case original Neuron suite. The complete combined suite is 259 cases:
252 library cases and seven kernel-router example-harness cases. The example
main and all external data-study wrappers remain outside this qualification.

The selector and flat arm call the original ridge fitter independently. The
flat arm receives the parent, actual upstream bytes, original plan and rows;
it never receives a fitted selector artifact or attempt as an input. The
one-dimensional fixture explicitly builds the prior matrix, including zero
new columns and the frozen uncertainty row. Both arms preserve actual input
and feature-column order, bias regularization, the F64 solver, Q24 rounding,
full output refusal and the same original objective.

Two fixed priors and two fixed edge prices compare complete fitted bytes and
scores. Cold deserialization and fresh, independently encoded inputs compare
complete output objects. Identical artifact identities are appropriate here
because each arm independently repeats the same immutable Cell definition;
different Cell owners in a future experiment must retain their own identities.

Physical counters are independent for the two arms. At each prior/price
setting, each arm performs two fits and 4N training/scoring forwards, followed
by four fresh comparison forwards. A separate control counts both refused
fits and preserves refusal of an unused upstream value, including a real
encoder call without any subsequent fit. These counts are mechanism evidence,
not task-quality, CPU-speed or statistical-independence claims.

## Qualification

The input was reviewed before formatter preparation #7824. The actual original
formatter produced new test blob
`651c2c00cdd483503aeea3833911003d02f6a54b` in
run46612706818/job142521732078. Source stage #7825 freezes those exact bytes.

The branch-scoped native runner requires all 259 passing cases, all 13 named
edge/objective/selector/flat controls, zero skips and zero retries. It then
runs original scoped fix, final explicit-base format and unchanged-source
checks, with no tests after fix or format. Both actually executed test ELFs,
selected original workspace source/support files, original command output,
failure traces and the complete length/SHA-256 manifest are retained.

The runner emits command output and its structured result into the original
job log as well as preserving raw log files in the artifact. CPU/wall values
refer to build, tests and tooling; nested intervals must not be added together.
The immutable earlier 250/257-case source epochs and their failures remain
reachable. Protocol #7822 stays blocked: these controls establish equivalence
for an authored numerical fixture, not natural trajectory learning, general
task efficacy, spontaneous organization or useful-work qualification.
