# R18 cached two-norm gate — frozen qualification protocol

Date: 2026-12-14. New additive package. Do not modify any R16/R17 frozen source or evidence, and do not use or replace the unresolved conservative HIA operation.

## Question and semantic contract

R17 Direct's measured profiles spent about 39–41% of online CPU in decision certification. Those observations motivate a candidate, not a promised speedup. Add a sufficient prefilter to the exact Engine A witness: cache each residual column's squared norm once per immutable witness; accept only rows proved by that coarse bound; send every other row through the original frozen fast_guard.ResidualWitness.decide. Preserve every original Decision action, proposed action and reason, including abstentions, zero_rhs and first-index ties. No reduction of the historical refusal set is allowed.

For the same exact score winner a and every competitor b, let m=s_a-s_b, h=||x||², u_j=||R_j||², and lambda be the inherited positive integer ridge. The coarse positive-gap condition is m>0 and lambda²m²>2h(u_a+u_b). Since ||R_a-R_b||²<=2(u_a+u_b), this implies the original positive-gap pair condition. A row accepted by all coarse pairs therefore has the exact same residual_certified Decision as the original. Any failed pair, including m=0 ties, sends the entire row to the original decide method. zero_rhs is delegated before building or applying a new norm gate. The original exact fallback, not the coarse refusal, decides the returned action/refusal.

The cached norms belong to the exact immutable residual object and witness version. Never reuse them across state updates, refits, candidate weights or denominator changes. Do not trust caller-supplied norms. This is a local optimization, not authentication across untrusted cells.

## Exact implementation and range plan

Scope the new implementation to admitted Engine A Q24 witnesses: width 1..128, outputs 2..64, ridge 1..1,000,000, |Q_ij|<=8*2^24 and binary integer query rows. Other numerical profiles retain the original implementation. The original validated Q24 score magnitude is at most 2^34 and a score difference at most 2^35; this R18 implementation is not restricted to the HIA gate's smaller per-output native range or fixed ridge16.

Build u_j exactly. Use int64 squared products/sums only after proving width*max_abs(R)^2<=i64MAX; otherwise use Python arbitrary integers. If all resulting norms fit int64, an exact cast is allowed. Retain an arbitrary-integer path for larger values; no truncation, clipping, float norm, epsilon or floating solve as truth.

For a query batch with h_max, permit the vectorized coarse path only when 4*max(1,h_max)*max_j(u_j)<=i64MAX. This bounds pair norm sums, all scalar multiplication intermediates and final coarse bounds. Let B_max be that exact upper bound and t=floor(isqrt(B_max)/lambda). Positive m>t passes without squaring; any remaining positive m<=t has m*lambda<=isqrt(B_max), so its squared int64 product is safe. Set the winner's self-pair true. Tied competitors are never accepted by this prefilter. If the arithmetic bound fails, evaluate the same coarse inequality with Python integers, then use the same original row fallback.

Precompute at witness construction; charge norm construction, exact casts and cache allocation to witness time. Charge validation, score computation, integer gates, allocation, fallback setup and the entire original decide call on remaining rows to decision time. Duplicate score validation/computation on fallback is real work and must remain charged. No external norm cache or hidden warmup. Record coarse accepted rows, fallback rows, arithmetic branches and added norm-cache storage, distinguishing logical/array storage from whole-process peak memory.

## Frozen correctness qualification

Freeze new implementation sources and dependency identities before running them. Verify the original R17 seven-file manifest and original Direct four-file manifest; use the existing explicit one-LF R16 dependency restoration, preserving original repository bytes.

1. Independent mathematical pair checks and exact whole-Decision comparisons cover zero_rhs with nonzero proposals, zero query, positive ties with equal residual columns, common-mode residuals, the strict equality threshold, negative residual entries, maximum admitted Q coefficients and ridge, large norms that force arbitrary integers, exact cast after a conservative bound fails, empty batches, and retained-witness decisions after state insertion/removal. Include invalid row type/value/shape rejection parity. Predeclare a deterministic seed17021 suite of 512 small synthetic witnesses, widths in {1,2,4,8}, outputs in {2,3,5}, ridge in {1,3,16,1000000}, signed residual scales in {0,1,2^15,2^31,2^54}. Synthetic residual tests check implication/equivalence to the frozen numerical method; they are not authentic fitted ridge states.
2. Reuse the frozen 108-system Direct Fraction oracle (100 ordinary plus 8 zero-candidate fault systems) with the new state dependency. On each issue, also compare the complete Decision tuple to the original base witness on the identical rows and snapshot. No changed proposals, statuses, refusals or zero_rhs/tie behavior are allowed. Floating candidate solves remain untrusted.
3. Replay the complete inherited insert/withdraw stream at batch widths8 and256, once for retained RLS and once for fresh Direct: four qualification streams in order RLS8, DIRECT8, RLS256, DIRECT256. Shadow-compare every new decision against the frozen original witness on identical inputs. Independently compare all prediction/proposal/status arrays to the original pinned R16 Q24 arrays; any difference is saved and fails qualification. All original sample IDs, dataset, feature/action order, ridge16 and candidate-generation definitions remain unchanged.
4. Preserve original state-rebuild checks and all counters. Save every array and per-stream report; do not drop failed or slow streams. Budget one execution of this correctness qualification, target at most600 seconds on the available CPU and less than20MiB added artifacts. No repeated timing runs in this stage.

Shadow baseline evaluation and Fraction checks are additional qualification work and must be recorded in complete entry CPU/wall. The instrumented qualification is not a performance experiment. Do not infer speedup from it, old cross-host timing, operation counts or coarse-gate coverage.

## Later measurement and refusal conditions

A cloud performance comparison, if authorized after qualification, requires its own immutable source/workload identity, randomized same-host arm order, complete repetitions and new preregistered timing protocol. Norm construction and all remaining fallback costs stay inside the online boundary. The independent r18_sparse state optimization is not silently enabled here; any future combination is a separate arm.

Any unsound coarse acceptance, whole-Decision mismatch, frozen array change, cache/version mismatch, source identity failure or unexplained arithmetic overflow stops the affected qualification. Preserve partial artifacts and traceback. Disk-full conditions must not overwrite prior evidence. This package can close an exact local implementation-equivalence gap, not distributed useful-work utility, new task generalization, circuit emergence or foundation-model superiority.
