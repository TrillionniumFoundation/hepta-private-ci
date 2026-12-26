# Weighted finite-law native check

Base: 8f2b580047987cd78ae07906e10191863797acf0. This is an isolated numeric Cargo projection, not a full hepta-ndu or workspace build. No RunStart, scheduling, production admission or consumer is activated. The real hepta-types dependency and the five numeric modules plus their three existing unit-test files are copied byte-for-byte from the base; the manifest records their Git identities. No fake Digest32, authority or regression implementations are used.

The applied repository change consists only of the new private weighted_conditional_moments module, its sibling tests, and four public re-exports in the existing research lib. Existing modality_portfolio exports remain intact. Cargo.toml/Cargo.lock changes here belong solely to this disposable validation projection and are not repository patch proposals.

The fixture plan is eight new tests: nonlinear unequal masses with independent population fractions; asymmetric standardized two-point law in increment and rate units; correlated 2D/two-utility regression through the actual Q24 conversion; validated zero-mass support and covariance degeneracy; scaling overflow protection with two positive-mass-loss refusals; malformed domains; law/source/order identity; 512-atom shifted support. The three old test files remain unchanged. Ordinary F64 tolerances are functional checks, not directed error bounds.

Test commands use just fmt and just test, with the original repository nextest runner. The small local profile fixes one test thread and zero retries. Dependency resolution is offline against the existing sha2 0.10.9 and pretty_assertions 1.4.1 cache. Full crate/Bazel/consumer CI remains outside this check.
