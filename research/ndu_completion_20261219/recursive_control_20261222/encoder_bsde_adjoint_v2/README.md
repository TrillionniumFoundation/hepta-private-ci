# Encoder → continuous NDU parameter adjoint

This directory contains the reviewed smooth Brownian profile and one actual bounded analytic reference. It retains the original draft, independent peer, exact source and source-only status in PEER_SOURCE_BUNDLE.json; that frozen status has not been rewritten after execution.

## Mathematical result

The initial encoder receives p0, drift receives p, diffusion receives q, the recursive driver receives Gamma and the explicit terminal composition receives Gamma_T. Credits are accumulated into the same parameter version. The selected public filtration must support the required Brownian martingale representation. Difference quotients converge in S2/H2 under the stated uniform S4/H4 estimates. Z is the primal noise coefficient, not the model-parameter gradient.

## Actual analytic reference

Root invoked the exact frozen EXECUTION_CELL.js once. All 36 rows and 404 recorded checks passed. Omitting the encoder seed has 18 nonzero counterexamples; substituting primal Z for state q has 12; omitting Gamma covariation has 12. The run used 1261 Fraction constructions, 5402 marked raw operations and 1436 GCD steps; maximum raw/normalized integer lengths were 5/3 bits. The 4 ms elapsed value describes only this V8 reference.

The finite checks use exact rational identities and analytically proved Gaussian moments for fixed beta at sigma=phase=0. They do not simulate Brownian paths, validate a BSDE solver, test a trained model, or verify the profile declarations against real data. No H, Rust, HIA, RNG, external model, training or old reference was invoked.

## Evidence

- PEER_SOURCE_BUNDLE.json: immutable source blob 84bee6dc3c8b181dde34abf8511d34d16005a615, 86882 bytes, SHA256 247a605bddeea5ee465103798e569d5dd094d0552caf61d6f907bcefa52f40a6.
- ACTUAL_RESULT.json: complete actual result; ACTUAL_RESULT_PRETTY_PIN.json records the separately retained pretty representation. Published compact JSON is semantically identical.
- RUN_STARTED.json and EXECUTION_REQUEST.json: one invocation and the exact source identity.
- ROOT_REVIEW.json: source joins, mathematical scope and output-budget qualification.

A full encoder backward path, physical event-law parameter derivative, shared-model optimization and independent task improvement remain separate implementation and validation work. The production branch is unchanged by this evidence publication.
