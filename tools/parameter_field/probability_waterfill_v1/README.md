# Exact rational probability row update

This is an isolated implementation and static-review deliverable. **The supplied tests have not been run.** No Gaussian model, dataset, labels, training loop, Git branch, native loader, payment or consensus state was accessed or changed.

## Files

- SPEC.md: fixed functional domain, certificate fields, budgets and six synthetic test groups.
- waterfill_exact.py: exact finite-active-set solve_row and probability_step.
- verify_waterfill_exact.py: separate KKT certificate reader; it does not import or call the producer.
- test_waterfill_exact.py: six unittest groups, including positive boundary cases and explicit refusals.
- STATIC_REVIEW.md: source-level findings and limits of the review.
- STATIC_PARSE.json: AST-only receipt, not a test log.
- SOURCE_FREEZE.json: final byte identities and explicit execution status.

All arithmetic uses the standard-library Fraction implementation. There is no floating root search, approximate projection or gradient-optimizer step in the module. The independent reader shares this arithmetic library, so its separate computation path is not infrastructure independence.

## Calling the APIs

The following is usage documentation, not an executed example:

```python
from fractions import Fraction as Q
from waterfill_exact import solve_row, probability_step, to_record, WaterfillError
from verify_waterfill_exact import verify_row, verify_step

row = solve_row((1, 9), (Q(1, 5), Q(1, 5)))
row_record = to_record(row)
row_check = verify_row((1, 9), (Q(1, 5), Q(1, 5)), row_record)

B = ((Q(1, 2), Q(1, 2)), (Q(1, 4), Q(3, 4)))
C = ((1, 3), (0, 0))
step = probability_step(B, C, Q(1, 2), Q(1, 10))
step_record = to_record(step)
step_check = verify_step(B, C, Q(1, 2), Q(1, 10), step_record)

# A caller should persist WaterfillError.to_record() on refusal.
# Budget exhaustion is a refusal, with no approximate fallback or silent retry.
```

Inputs may be exact Fraction, exact built-in int, or bounded decimal-string rational records. Output values remain Fractions until to_record converts them into reduced numerator/denominator records suitable for JSON. A zero-count row is preserved exactly and has no positive-weight row-solver certificate.

The caller supplies C. This module verifies its numerical domain and the resulting row update; it does not establish the provenance of counts or a relationship between C and an external dataset. The profile is a numerical research primitive, with no PoN or service-admission authority.

## Future execution gate

After separate authorization, a reviewer can run the six supplied groups from this directory using:

```text
python -B -m unittest -v test_waterfill_exact.py
```

That command was **not run** while producing this package. STATIC_PARSE only reads source text and invokes ast.parse; it imports or executes none of the three delivered Python modules. A complete global-convergence theorem for a fixed-Gaussian-gate training loop is outside this source package.

