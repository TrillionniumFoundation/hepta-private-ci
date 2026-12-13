# Pre-evaluation implementation repair

The first `prepare` attempt failed at the dtype-check call before qualification,
candidate bundling or any fresh-data generation. The keyword label `input=x`
collided with the existing `params['input']` weight array when both were passed
to the diagnostic helper. Python raised TypeError before neural computation.

The repair changes that diagnostic label to `observations`. It changes no
equation, parameter, task, candidate, precision condition or threshold. The
original source seal, exact failed source copies and failure receipt remain in
`precision_run/`. The repaired attempt writes a new `precision_run_v2/` directory.
The original experiment protocol remains unchanged.
