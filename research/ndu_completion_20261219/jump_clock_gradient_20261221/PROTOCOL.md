# Exact generation-clock gradient qualification

This is a source-only candidate until the three source files, plan and execution
wrapper have been reviewed, frozen and published. No random simulation, model
loading, NumPy, Torch, dataset reading, optimizer update or price selection occurs.

The fixed Cartesian plan contains 144 finite absorbing chains and 4464 possible
paths. Every nonabsorbed step has jump probability theta * horizon / steps.
Every active step is charged at its beginning. This is the stated discrete law,
not an exact exponential holding-time simulator.

The implementation compares explicit weighted path enumeration with the analytic
derivative of a closed geometric-sum value. It verifies 1188 exact Fraction
equalities/inequalities, including all 36 zero-cost cases where an event-only
score strictly overestimates the derivative. Missing-survival estimates, direct
cost derivatives, all parameters and both constant baselines are retained.

Each N has one result shard; no selected examples replace the complete grid.
An existing output directory is rejected. The first failure stops later cases,
records the active case and preserves completed shards. A 60-second internal
window is checked before each case; the external owner must separately bound
the actual process and retain its true wait result, stdout/stderr and manifest.
The internal RESULT is insufficient to claim execution success.

Source identities and interpreter bytes are checked before and after. The source
freeze fixes the plan and all three source files. The publication is a full Git
commit. A successful finite check is evidence for these models and formulas, not
a qualification of a real multimodal rate kernel or a speed measurement.
