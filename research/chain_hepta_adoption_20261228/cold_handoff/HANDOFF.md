# Controlled cold read from reopened objects

Supply the output from an independent store process and its transport
receipt. The plan binds each fold to its packed and expanded fingerprints,
window order, predictions, scores, normalization and hit count from the
earlier independent F reader. Pin the receipt SHA-256 and the ordered list
of groups separately. A group such as 02 is model 0 followed by model 2.
Do not combine the models into a single classifier. All touched objects
must pass the complete-object policy before extraction.

The executable is invoked twice per fold with the radix implementation,
once on the first window and once on all 2,280. The reader receives only
the executable, expanded model, selected unlabelled windows and a minimal
runtime in a fresh network-isolated namespace. Label comparison is outside.
Require the exact original score, decision and normalized-input fingerprints
and check the repeated first score. The end time includes local checking.
The interval from the transport receipt to the start is an orchestration
gap. Do not treat it as a continuous benchmark.

Run in a new test directory with the controlled plan.json. Provide the
receipt directory, comma-separated groups, pinned transport receipt digest,
absolute reader path and the prepared windows.npz, in that order. Linux
with bubblewrap and NumPy is required. The fixed input is derived from
Barshan and Altun, [UCI Daily and Sports Activities](https://doi.org/10.24432/C5C59F),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This is a test
harness. Actual network distribution, external adoption, training quality,
consensus and payments require independent evidence.
