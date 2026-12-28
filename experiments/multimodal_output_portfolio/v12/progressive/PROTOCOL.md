# Four evolving outputs under a hard refinement cap

Keep the input fixed. Use all available inputs and the frozen joint seed 11
positive-coordinate model. Estimate the initial code distribution once. For
each of the four heads, deliver at least a draft. Generate up to two residual
layers per head from the learned codebook. Use centered singular vectors,
starting with two components, then four, then the complete learned output.
Recover valid media ranges and normalize the text at every possible exit.
The decoder ID is the mode of the estimated initial distribution throughout.

Allow four optional generation slots. In a slot attempt an increment for one
head. It commits before the deadline or expires, with no partial overwrite.
The hidden machine state is a fair draw per request. Success probabilities
in text, audio, image, video order are (.95,.90,.55,.50) or (.55,.50,.95,.90).
Only the bit from the chosen generator is observed. These are synthetic
interruptions, independent of semantics, not hardware measurements. Also
run a deterministic service check. Do not infer speed or MAC parity from slots.

Compare no optional work, one slot per head, the best input-dependent count
allocation, the best input-dependent list with retry on failure, a myopic
one-slot policy, joint feedback with the true service law and feedback for
a sum of individual head qualities. Hold the original exponential utility
fixed for evaluation. Fit no parameters to evaluation labels. Integrate
the interruption process exactly, then bootstrap requests in pairs.
New standard-noise groups use seeds 47492410 and 47492411, 2,048 requests
each with seen and held-out codes. Preserve ties, adverse results and
semantic errors. Include a callback execution of actual incremental
decoder arrays and independent exhaustive tests on a small tree.
