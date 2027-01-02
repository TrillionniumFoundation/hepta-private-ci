# SOURCE_ONLY interface and finite work contract

The new module is mm_acceptance.py. Its only project runtime dependency is the unchanged joint_moment_state.py, 11423 bytes / SHA256 1287a5be501790bb2409adc2c90a96637917ff242bdcc7b8eb0910a7c60141db. Other imports are standard-library fractions and re. The old global_ndu_embedding.py is included as a source reference and is not imported or called.

No owner, launcher, activation, model call, filesystem write, square-root call, external library or qualification run is part of the new mathematical module. All current files are SOURCE_ONLY. Existing saved test NDU actual is separate and is not rerun or relabeled as an MM execution.

## A. certify_edit

Keyword-only inputs:
- old_mean, old_second, new_mean, new_second: exact tuple(Fraction lower, Fraction upper), covering the reference/surrogate moments under the declared comparison.
- beta, delta, eta, scale: exact Fraction; beta in [0,4], delta in (0,4], eta in payoff_box, scale in [1,64].
- payoff_box: exact tuple(Fraction L, Fraction U), -4<=L<=U<=4.
- baseline_actual_mean, baseline_actual_variance: exact endpoint tuples for the actual baseline law, independent of the surrogate moment bands. The former is inside the payoff box; the latter inside [0,(U-L)^2/4].
- baseline_root: exact nonnegative endpoint tuple [slo,shi], slo>=1. It must cover sqrt(1+v/delta) for every v in baseline_actual_variance. The source checks both squared inequalities. shi is allowed above 64, subject to the inherited arithmetic bit gate.
- error_old, error_new: explicit exact nonnegative Fraction bounds on absolute G discrepancy from each surrogate to its respective actual law, at this common eta/scale. These errors must include any claimed numerical/model/statistical discrepancies not already included in the moment bands. They are not moment or root error bounds.
- threshold: explicit nonnegative exact Fraction, in the same J units. Acceptance requires lower>threshold, not >=.
- comparison: exact dict with the structure below.
- journal: a fresh exact dict, caller-owned and retained even if the call raises. Invalid/nonfresh journals are refused by Work before this module has an admissible journal.

comparison has exactly:
    schema = "hepta.global-ndu.mm-comparison.v1"
    objective_family = "global_terminal_ndu" or "global_terminal_empirical_quality"
    baseline = {input_law, terminal_contract, cost_contract, units,
                policy, execution_law, moment_evidence}
    candidate = {the same seven keys}
    baseline_anchor_evidence
    evaluation_error_evidence = (old_error_evidence_sha256, new_error_evidence_sha256)
    parameter_freeze

All identity values are exact lower-case 64-character SHA256 strings. The first four baseline/candidate labels must match. Their policy, execution_law and moment_evidence may differ. parameter_freeze identifies one comparison freeze containing both versions and the common auxiliary parameters; it does not require equal parameters. The input_law refers to the same external input population, rather than equality of policy-dependent outcome laws.

Identity strings are not authority. This kernel checks declared equality/shape only. An outer binder must verify full source/input files, unchanged policy versions during the observations, law/coverage evidence and cost accounting. Placeholder hashes are not actual evidence.

Bounded-moment checks are necessary interval constraints: mean and second-moment ranges, a nonempty nonnegative variance enclosure, and the global diameter variance bound. They are not a sufficient moment-realizability or joint-coverage test. A returned arithmetic bound remains conditional on the declared actual and surrogate laws existing with those moments.

Return:
- a plain dict with Fraction values, no dataclass object;
- surrogate_G_difference, baseline_actual_anchor_gap_upper, actual_J_gain_lower, strict_threshold and surplus_above_threshold;
- CONDITIONALLY_CERTIFIED only for a strict positive surplus;
- NOT_CERTIFIED otherwise, including valid negative and inconclusive results;
- actual_coverage_admitted, cost_ledger_admitted, policy_activation, parameter_update_performed and global_policy_optimum_claimed all false.

The kernel does not treat numeric acceptance as external authorization. It does not label a NOT_CERTIFIED comparison as a proven loss.

## B. finite_scale_truncation_bound

Keyword-only exact Fraction beta, delta, payoff_box, maximum and a fresh journal. Domains match A, and 1<=maximum<=64.

It checks the exact inequality maximum^2 >= 1+(U-L)^2/(4 delta). If true, the whole-box truncation loss upper bound is 0. Otherwise it returns beta*(U-L)^2/(8*maximum), with whole_payoff_box_optimal_scale_covered=false.

It does not call or alter the original outer_grid_bound. It is an explicit alternative accounting term for a deliberately truncated variational maximization. It must not be deducted again when A's baseline anchor gap already includes the same missing scale.

## C. Arithmetic and prefix retention

Every admitted scalar must be type Fraction, not int/bool/float/Decimal or a subclass. Each numerator and denominator is at most 256 bits. Work retains its unchanged 8192 checked-operation limit. This new fixed-shape interface normally uses only:
- certify_edit: exactly 48 checked arithmetic operations on complete return;
- finite_scale_truncation_bound: 8 when the box is covered, 11 otherwise.

These are static call-graph counts, not measured actuals or CPU bounds. Comparisons, Fraction normalization, Python operations, allocation, source/input reads and serialization are not counted as checked arithmetic.

With 256-bit operands, individual unreduced add/sub arithmetic can create up to 513-bit numerator and 512-bit denominator temporaries; mul/div products have up to 512 bits. The 256-bit guard is a result check, not a claim of zero temporary allocation.

Each number admission is recorded before its check; each accepted identity is recorded before later checks; stages, list prefixes and root intervals are attached before fallible operations. Work's current_operation retains the failing operator and admitted operands. Results not returned by Work are not invented or marked completed. The input caller must retain its original argument record separately, including rejected non-Fraction values. This is not a sandbox for arbitrary hostile Python objects.

## D. Serialization and resource boundary

For a future bounded owner, use exact Fraction wire
    {numerator_hex: hex(numerator), denominator_hex: hex(denominator)}
and ordinary JSON primitives/arrays/maps. Do not convert Fractions to float. The success return and journal contain no bytes, tensors or dataclasses; no recursive cycles are introduced. prepared_result refers to the same plain result but does not refer to its containing journal.

A suitable input admission is a <=32 KiB canonical metadata object, no arbitrary code, <=512 bits per raw rational component for refusal evidence, at most the fixed schema fields above and 64-character labels. Successful retained Fractions remain <=256 bits. This fixed shape has fewer than 256 retained Fraction occurrences even when both return and full journal are serialized, fewer than 768 structural items and bounded literal/name strings. Using a conservative 320 bytes per Fraction occurrence, 128 bytes per structural/name item and 8192 bytes for identity repetitions, current-operation strings and the error record gives 188416 bytes, below 256 KiB, for the complete pair. A successful journal alone is smaller. Invalid/unbounded Python inputs do not inherit this serialized-size claim.

A later owner should enforce, rather than assume, a 256 KiB result limit and retain any failure prefix with a separate bounded error record. No physical execution/free-space/interpreter binding is supplied or claimed by this source-only packet. The old 8192-operation limit is not a completion guarantee; no experimental wall-time claim is made.

## E. Minimal review obligations, not a new actual menu

The accompanying theory gives a positive exact-contact case, strict-threshold equality, a common-fee omission counterexample and the small-delta scale truncation counterexample. Boundary cases also include signed negative mean coefficients, reversed bands, missing identities, float values, negative explicit errors, a bad squared-root enclosure and a late 256-bit refusal. None was executed in this packet. No previous 133/32/24 or saved video solve is replayed.

