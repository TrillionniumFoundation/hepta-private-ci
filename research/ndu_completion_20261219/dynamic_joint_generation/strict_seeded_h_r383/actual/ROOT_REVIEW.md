# Independent review of the saved seeded-H execution

The complete original result from job 1a2cda7741c-13a23-57ed passed 18394 exact-integer/rational predicates across all 36 cases and all 188 completed anchor/midpoint steps. Including two accepted explicit domain calls and the refused lower-domain call, the original run recorded 191 new H evaluations. This review performed zero new H, square-root, inverse, model or provider calls.

The reviewer checks the complete frozen source/input identity, both original baseline encodings, every signed residual and slope division, outward dyadic rounding, interval nesting, the stated midpoint width recurrence, final widths, input/output bit bounds, domain gates, work counters and all aggregate comparisons. It verifies the 22 saved baselines against the complete prior v2 and g002 reports rather than trusting the successor's copied baseline labels. It retains all four cases with increased H work.

H(c) enclosure correctness uses the pinned strict_h v2 source theorem and its prior qualification. This is an independent review of the saved inverse trace and joins, not an independent re-evaluation of the transcendental H primitive or a whole-model result.

## Reproduction

verify_saved_seeded.mjs exports verifySavedSeeded(actual, inputs, freeze, oldV2, g002, outer). Pass the complete parsed JSON documents identified in ROOT_REVIEW.json input_pins, together with the original RESULT.json as outer. It uses only JavaScript BigInt arithmetic and performs no I/O. The returned predicates refer to these fixed inputs; source identities and complete original byte pins are retained in the published review.

The first reviewer stopped at the baseline join because v2 stores a Fraction as an object with numerator and denominator, while g002 and the successor store a two-string pair. The correction accepts exactly those original schemas and validates canonical rational values. ROOT_REVIEW_ATTEMPT1.original.json retains that reviewer source and failure. The scientific execution and originals were not changed or repeated.
