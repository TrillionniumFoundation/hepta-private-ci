# Pulse history and continuous log-boundary messages, R3
Frozen before seeing training outcomes for this model family. Historical public regression only. Shared split, seed order, optimizer, warmup and metrics with matched_baselines/PROTOCOL.md, including 1.000 s and 1,504 updates as two separate operating points. Do not select seeds or models by public accuracy.

|File|SHA-256|
|---|---|
|training/inputs.bin|d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8|
|training/labels.u8|05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7|
|public_test/inputs.bin|6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81|
|public_test/labels.u8|d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1|

Reuse matched_baselines/run.py with in-memory model registration and its original benchmark timer. Same train stream, eight observed points, flatten all eight outputs, CPU single thread, 26 states and 3,598–3,650 coefficients. Three seeds 123, 456, 789. Log additional process time and omit setup from timed update budgets for all models. This is a model/implementation comparison. Include all outcomes and reverse-order diagnostic. Full scores, per-step times and weights retained externally.

Flow solves the R2 cost feedback implicitly at each observation with trainable affine input projections and recurrent state, state-dependent observed x in [.03,.13], gains in [.0625,.4375] and the negative-drift HX parameters. At each observed point all eligible mass is clamped to the new x. F is the probability of crossing within .1 model time. A cohort that fired spends exactly one full subsequent frame unavailable. Its next eligible frame starts under the same input clamp as all eligible mass. The recurrent output is a convex blend of the last message and normalized physical log boundary, weighted by firing mass. This sampling convention does not carry an unresolved diffusion distribution between observations. Stationary prices are used as local features of this controlled process. They do not price its global nonstationary trajectory.

Ablations trained independently from paired seeds with identical initial shared tensors. NoWait has no waiting frame. Mid freezes only channel arguments at the midpoint but solves the full cost curve. Risk disables equity. Equity disables counts. NoPrice removes both gain terms. Gate uses a tanh candidate and sigmoid crossing gate, retaining the same waiting recurrence. Compare no-feedback and no-wait controls, never replace a failed fit. The matching baseline preflight must verify two parameter directions per block per arm to absolute tolerance 2e-7 before fitting. Check actual cost residual below 1e-9 and independently reconstruct saved outputs after training. No presumption that the HX mechanism improves accuracy or time.
