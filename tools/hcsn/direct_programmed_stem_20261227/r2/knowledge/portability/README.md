# Import persisted policy weights without changing their identity

The observed defect is an import rule, not an identity collision or an error
in the declared physical dynamics. Two machines running identical Python
sources and NumPy 2.3.5 authored slightly different binary64 alpha tables.
Each artifact correctly had its own content identity. The old loader rejected
a valid foreign artifact because it required the receiving machine's fresh
alpha compilation to have exactly the same bytes.

## Actual diagnostic

`diagnose.py` records source hashes, all input and derived tensors, exact float
hex values, bank identity, typed action costs, and actual model identities.
The two retained runs are Python 3.12.16 locally and Python 3.14.4 on Pocket4.
They have exactly identical source contracts, bank snapshots, typed profile
costs, physical/input tensors, event weights, prediction weights, and protected
digests. Only value coefficients differ:

| Artifact | Table | Different entries | Maximum absolute difference |
| --- | --- | ---: | ---: |
| Provider prices | alpha_2 | 2 | 2.7755575615628914e-17 |
| Provider prices | alpha_3 | 41 | 4.440892098500626e-16 |
| Literal seed prices | alpha_3 | 32 | 4.440892098500626e-16 |

`COMPARISON.json` retains every differing index and both exact float hex values.
Different NumPy/BLAS accumulation or kernel rounding is a plausible explanation;
this experiment does not identify a particular backend or instruction as the
cause. Cost rounding and changed physical-law coefficients are excluded for
these actual two inputs by byte comparisons.

## Separate loader API

```python
from .knowledge.portability import portable_weights

skill, validation_report = portable_weights.restore_skill(
    persisted_skill_payload,
    expected_identity=published_skill_identity,
)
policies, validation_report = portable_weights.restore_budget(
    persisted_budget_snapshot,
    skill.generation,
    expected_identity=published_budget_identity,
)
```

The caller supplies the expected published content identity explicitly. No
identity is rounded, normalized to a local compilation, or replaced by a hash
of a tolerance-rounded table. The loader retains all persisted alpha bytes,
rehashes their actual content using the existing frozen identity algorithms,
and returns the original identity. Arrays have immutable byte owners.

Checks for physical/input tensors, action/child topology, source identity,
event/prediction weights, exact rational budget costs, finite numbers, array
shape, generation identifiers, and Boolean misuse remain exact. Only alpha
equality with a newly compiled local table is replaced. Unsupported physical
differences are rejected. This is intentionally narrower than arbitrary
cross-platform floating-point reproducibility.

The loader calls the existing compiler as a structural and physical-law
reference but consumes the persisted value coefficients in inference. All
coefficients are also checked independently against exact Fraction recurrence
over the stored binary64 law tensors. The fixed absolute coefficient error
budget is `epsilon = 2**-40`. This is an explicit numerical accuracy contract;
it is not a fitted parameter or an identity comparison tolerance. Actual input
law coefficients, including stored net rewards and discounts, are interpreted
as exact binary rationals for this check. It does not claim they equal an
unrounded real-valued physical law.

The returned `validation_report` gives the maximum observed coefficient error
as both a display float and an exact numerator/denominator pair. It also gives
the fixed bound, checked coefficient count, whether local recompilation happened
to agree, and explicit scope limits. Hashes and caller-supplied pins provide
integrity and binding; this module does not authenticate callers or issue
external-action authority.

## Error implication

For any normalized nonnegative belief b, if each loaded coefficient satisfies
`abs(alpha_loaded[s] - alpha_exact[s]) <= epsilon`, then

\[
|b^T\alpha_{loaded}-b^T\alpha_{exact}|\leq\epsilon.
\]

This follows by taking the convex combination of the componentwise errors.
Over the same admitted policy set, an exact argmax of loaded coefficient values
has at most `2*epsilon` regret relative to the exact declared-law optimum.
Budget-policy membership is unchanged because all worst-branch rational costs
and topology checks remain exact.

This bound concerns coefficient values and mathematical dot products. Runtime
floating-point dot-product error, posterior-update rounding, and subsequent
Q24 head quantization are separate effects. A receiving provider must retain
its existing bounds for those operations. The module does not claim bitwise
identical future arithmetic on every architecture.

## Provider integration boundary

The retained v1 provider and frozen budget compiler are unchanged. Integration
belongs in an explicitly separate provider profile with optional published
artifacts. Its declared input/physical consistency check must remain separate
from the alpha identity check. Comparing a loaded skill's entire identity
against a fresh `skill_for_bank` compilation would reintroduce the same defect;
compare their declared inputs and physical weights exactly instead, then use
the explicitly pinned imported alpha identity.

Past state and spending must be preserved during adoption. The existing scope,
generation, revision, rollback, and exact-budget contracts remain necessary.
If recompilation changes a physical tensor, this loader fails rather than
silently applying a value-table error allowance to the physical model.

## Qualification

`qualify_portable.py` imports the actual local and Pocket4 skill payloads and
budget snapshots on each receiving runtime. It demonstrates the old strict
import failure, preserves every authored table byte and identity, checks actual
session continuation, retains budget feasibility, and rejects changed physical
weights and rational costs. It also constructs an inaccurate alpha artifact
with a correctly recomputed content identity: the independent Fraction check
must still reject it. Boolean, shape, generation, and nonfinite corruptions are
tested separately. There are no optimizer steps or GPU weight updates.

The optional `--peer` argument imports a checkpoint emitted by the other
runtime and checks continuation under the same pinned artifact. All runs use
fresh output directories; their exact artifact paths, source hashes, and
observed results are retained in the adjacent research evidence.
