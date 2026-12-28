# Independent runtime review of multi-teacher federation V2

## Review identity and decision

Reviewed the complete 13,499-byte `multiteacher-federation-derivation-v2.md`, SHA256 `8537fafe0361e9e41d55e6d8966a082ae1cbcd4d1fc8aaf7c3672963f079ca38`, and the complete 13,021-byte `dynamic-circuit-tracking-v2.md`, SHA256 `c27d130d5c37adcbed6089a83d6f094b339b81432bf435dc2c6f3b9851862b3c`. The previous V1 review and its source snapshots remain separate retained originals. This is a static mathematical and interface review. No teacher, solver, Rust test, model, Fraction control, benchmark or paid API was executed by this review.

The V2 revisions address C1–C3 from the original runtime review. The algebra and stated implementation limitations are accepted within the conditions below. This acceptance is not evidence of observed useful work, training acceleration, source authorization, live model adoption or a completed foundation model.

## 1. Teacher pooling, utility and identification

The finite teacher/output alphabets make the conditional entropy difference well-defined and finite. A normalized student that is positive on the mixture support permits the log-loss/KL identity; it need not be positive outside that support. A particular student's expected KL can still be infinite. The comparison of optimal risks is between unrestricted conditional families, not an assertion that a finite implemented Cell attains either optimum.

The identity-blind optimum is the teacher mixture, and observing teacher identity improves the ideal optimum by `I(Y;J|X)`. This is a statement about imitation log loss. It does not select the teacher with the best task outcome. The two-world utility obstruction now explicitly assumes that neither an outcome nor another distinguishing signal is observed. That qualification is necessary: informative outcomes would change the observation experiment.

The rank-deficient linear-head example and hidden-coordinate permutation example correctly show that observed behavior does not identify a unique original weight tensor. They do not show that observable behavior can never be learned. The observable interface and the representation compatibility contract remain distinct.

## 2. Exact statistics and representation transport

The explicit finite nonnegative weights and positive anchor strength give a positive-definite `S` and a unique ideal real solution. Anchor-once federated addition is correct for a common feature/output/anchor cohort with disjoint observation identities. The identical-matrix overlap counterexample still establishes that aggregate `S/B` alone cannot determine the deduplicated union.

For invertible `a'=Ta`, the stated `W'=T^-T W`, `Lambda'=lambda T T^T`, `S'=TST^T` and `B'=TB` preserve the original quadratic objective. C1 is resolved: the same-strength `lambda I` is preserved exactly by orthogonal `T`; a scaled orthogonal transformation preserves isotropic form with a changed strength. The scalar `T=2` example distinguishes the correct transformed prior from blindly retaining the old one.

C2 is also resolved. The reviewed implementation has scalar `lambda_raw` and a diagonal anchored prior, not a public arbitrary-SPD-prior transport API. Its actual Q12 hidden features and fixed bias do not automatically remain valid under a general real invertible transformation. New nonlinear or appended features need historical re-encoding or a separately valid transport argument. Exact objective values additionally need the constant term. The existing retained-row expansion path does not establish arbitrary real-coordinate transport.

These interface observations refer to the source snapshots retained with the V1 review; this V2 review does not infer that an unsigned statistical identity establishes source-use permission, revocation handling or serving ownership.

## 3. Dynamic V2 envelope: exact meaning of the drift symbol

The formula used in section 7 is the formula from the separately reviewed dynamic V2 proof, not the earlier fixed-point-drift notation in `NATIVE_TRACKING.md`. In this review and the publication README, its symbol is fixed as

`delta = a uniform upper bound on sup_x ||F_(t+1)(x)-F_t(x)||_w`

for complete maps on one common invariant product domain and one fixed weighted maximum norm. It is a per-logical-transition map bound. The fixed-point displacement is bounded by `delta/(1-kappa)`; these two quantities must not be substituted for one another.

The underlying proof requires every admitted map to satisfy a common `0 <= kappa < 1`, actual update error at most `epsilon`, state age at most `D`, internally consistent parameter version age at most `P`, and coverage within each `H` transitions. Mixed delayed coordinates belong to the product domain. With `B=H+D`, the endpoint/history envelope is

`R = epsilon/(1-kappa) + (B+P)delta/(1-kappa) + B delta/(1-kappa)^2`.

The finite-block argument correctly bounds histories against a fixed endpoint target, obtains coverage after `H` steps, and accounts for the moving target over `B` steps. It gives the stated geometric bound at the block endpoints/history windows. An invariant domain, complete-map consistency and the fixed common norm are essential; independent per-version spectral radii do not suffice.

Writing `g=1-kappa>0`, for a prescribed tube `tau>epsilon/g` a sufficient drift budget is

`delta <= (tau*g^2-epsilon*g) / (B*(g+1)+P*g)`.

Consequently larger `H`, with the other quantities fixed, decreases this sufficient budget. This is not a necessary lower bound on actual trajectory error. At equality with the limiting floor, a positive transient can still prevent a finite-time terminal target. State-space growth requires an explicit fixed-dimensional embedding or a separate transition theorem.

V2 names the underlying theorem without defining `delta` inline. The definition above is a source-bound clarification for readers; the reviewed V2 original is preserved byte-for-byte. It introduces no changed theorem, new numerical result or new runtime admission.

## 4. Scale, capacity and language claims

C3 is addressed by counting scheduling blocks rather than raw scalar coordinates. If at most `b` of `n` required blocks update per logical step, every-`H` coverage needs `H >= ceil(n/b)`. This cannot be converted to a wall-time throughput statement without the actual scheduler and costs.

The work-conservation inequality is a necessary condition only under its stated admitted-demand, long-run-average and common fungible-unit assumptions. Equality does not ensure stable queues. Separate CPU/GPU/memory/network bottlenecks and population-dependent routing costs remain obligations. Increasing users increases both offered work and potential capacity; the count alone proves neither surplus capacity nor predictive improvement.

The HIA statements remain conditional implementation opportunities. A correct bounded operator, solver or protocol does not supply missing predictive utility, representation completeness, ownership or source evidence.

## 5. Preserved empirical and literature boundaries

The already executed prequential P01 records both positive integer-objective improvements at every prefix and adverse realized regret against its zero comparator. Neither this V2 review nor the separate growing-basis existence theorem changes those original results. The growing-basis theorem needs its own fixed iid law, population orthonormality, growing truncation and precision conditions; it is not a reinterpretation of P01 as a successful regret experiment.

The primary-source descriptions in section 6 retain the root author's source provenance and caveats. This review did not independently retrieve those external pages or rerun their software. In particular, author-reported editing speed is not treated as a reproduced Hepta lifecycle measurement, and the presence of `backward` is not erased from the described method.

## Final scope

No new mathematical blocker was found after the V2 corrections. The source-bound meaning of `delta` above is required whenever the dynamic bound is quoted. Publication should retain V1, the complete V1 review, V2, this review, source snapshots and their byte bindings. All numerical examples here are deductions already specified in the documents, not newly executed controls.
