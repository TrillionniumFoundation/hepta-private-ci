# Qualification replay and directed numerical witness — frozen protocol

Date: 2026-12-29, America/New_York.

## Purpose and authorization boundary

The original cloud run retained 576 reporting rows and 48 qualification
decisions, but did not retain per-example qualification gains or complete
prefix evidence. This separate replay addresses that specific evidence gap.
It is not a new experiment, another set of independent worlds, another risk
budget, a hyperparameter search, or a recovery of the original historical
arrays. Original experiment files and the completed descriptive analysis stay
unchanged.

Root reviews and publishes this protocol and all replay code before any replay
starts. The published replay commit is supplied explicitly to the packager.
The stable resource request is
`ce99-cell-qualification-replay-20261229-v1`. No cloud request is submitted while
this package is a draft.

## Immutable inputs and unchanged computation

The original study commit is
`8bab0eae0c975322ba5e0313734268f72fa3f01b`. Required SHA256 identities are:

| Input | SHA256 |
|---|---|
| Original topology_experiment.py | `03cf5c75d4b2c3fd936f0ab7934cd9b0aa20afc54be03f05e9966fedcbf9e05a` |
| Original results.json | `18b8a3c942e6256028e4dde7d5dc40d5a55a4f23bf7fb15feeabb17f48deb86b` |
| Original PROTOCOL.md | `48c19bf2ca98c5666b9a07d96784b5627715ccda4c7807fc86b150910d118194` |

The wrapper imports the exact original source and calls its original `run`,
`run_seed` and `qualify` functions with the original argument dictionary.
The 24 seeds remain 29122026–29122049, with both original context kinds.
Training 2048, selection 512, qualification 8192, and reporting 2048 per split
remain unchanged. Models, regularization, selection grids, costs, controls,
draw order, and original floating acceptance logic remain unchanged.

The module-level qualification binding is temporarily wrapped by an observer;
the original function body and returned decision are used unchanged. A Python
line trace, restricted to that exact function code object and a unique line
anchor in the hash-pinned source, copies each control's already-computed gain
and loss before the original bound check. It also copies returned prefix
evidence for a digest and crossing mask. It does not replace gain arithmetic,
mutate inputs, consume a random stream, or dispatch another teacher call.
An existing tracing owner causes an explicit failure rather than replacement.

This is deterministic regeneration from the frozen mechanism. Matching outputs
would support reproducibility, not prove that these are the physical arrays
present in the earlier process.

## Retained observation witness

One NPZ is retained for each seed/context. All arrays use non-object dtypes,
and reads disable pickle.

| Array | Shape | Meaning |
|---|---:|---|
| gain | 8192 × 4, float64 | Exact stored binary64 normalized gains, in original control order |
| normalized_loss | 8192 × 5, float64 | Candidate followed by the four controls; task MSE/4 |
| declared_cost | 5, float64 | The corresponding fixed declared costs |
| gain_bound, alpha | Scalars, float64 | Original qualification scalars |
| truth_pair | 8192 × 2, uint8 | Generated first/second component identities, preserving draw order |
| binary_control_cross_mask | 8192, uint8 | One bit per original floating control crossing |

The index records exact source/reference pins, per-NPZ and array digests,
the original returned decision, alpha/threshold/stake float representations,
qualification target and prediction-array digests, and mixture stratum counts.
Raw target/prediction vectors and complete floating log arrays are not retained:
the complete gain/loss/cost witness and frozen source are sufficient for the
specific numerical qualification check, while keeping the artifact within
the declared collection profile. Their digests do not make them reconstructible
historical data or provide an independent physical-loss certificate.

The complete 48-candidate grid and every failure or partial observation are
retained. No failed seed is replaced. A failure of the unchanged original run
may leave subsequent candidates unexecuted; the index then reports incomplete.

## Exact input interpretation and three arithmetic processes

Each stored float gain is interpreted as its exact dyadic value, using
`Decimal.from_float`, not a rounded decimal display of the number. The numeric
claim is conditional on those observed values. It does not certify how a
physical task loss should have been measured, user identities, or the
conditional sampling assumptions of the original statistical protocol.

For control c, prefix t, and stake s, define
`W[c,s,t] = product(u <= t, 1 + s * g[c,u])`,
with W at prefix zero equal to one. The control evidence is the exact equal
mixture `E[c,t] = (W[c,1,t] + W[c,2,t] + W[c,3,t]) / 3`.

Three explicitly distinguished versions are checked:

1. **rational_stakes**: s is exactly 1/4, 1/2, 9/10. This is the primary
   mathematical interpretation.
2. **binary64_stakes**: each s is the exact dyadic value of the original float
   literal. In particular, binary64 0.9 is not exactly 9/10.
3. **rounded_binary64_products**: each multiplier is
   `1 + exact_dyadic(RN64(g * s64))`. This isolates the multiplication rounding
   entering the original `log1p` calculation.

The latter two are diagnostics. Their exact products do not claim that
floating log, cumulative addition, exponentiation and threshold comparison
are exact. Their classifications are compared against the observed floating
crossing masks. Numeric stake differences are recorded even when they do not
change any decision.

The strict gain bound is [-1,1], not the original floating check's tolerance.
Nonfinite or out-of-bound values fail verification. Such failures are retained
without clipping or relabeling them.

## Directed enclosure construction and proof obligation

Use precision 80 decimal digits, with distinct ROUND_FLOOR and ROUND_CEILING
contexts for every multiplication, addition and division. Exponent limits
are ±999999; division by zero, invalid arithmetic, overflow and underflow
raise explicit failures. No logarithm or exponential is needed for this
verification.

For each nonnegative product, begin with [1,1]. Compute directed lower and
upper factors, multiply the existing lower bound by the lower factor with
floor rounding and the upper bound by the upper factor with ceiling rounding.
Add the three lower products and divide by 3 with floor rounding; do the
upper operations with ceiling rounding. The factor minimum is at least 0.1
for the rational stakes and bounded gains; the other two variants are also
checked for nonnegative lower factors.

Induction gives containment: if the previous exact product and current exact
factor are in their intervals, monotonicity of multiplication of nonnegative
values puts their product between the endpoint products; outward rounding
preserves containment. Addition and division by the positive integer three
preserve it again. Subtraction of a negative gain is not replaced by a
one-sided approximation: the product g*s is rounded separately in each
direction before adding one.

The Python decimal documentation specifies exact float conversion and
context-controlled arithmetic/rounding:
[decimal documentation](https://docs.python.org/3/library/decimal.html).
The independent unit checks compare every endpoint with Fraction arithmetic,
including a subnormal dyadic gain, a threshold tie, a deliberately ambiguous
low-precision interval, a blocking control, a later decline after acceptance,
and a near-boundary rational/binary stake disagreement. These small checks do
not import or run the original study.

## Prefix decision requirements

The exact threshold is 960. At each prefix:

- **Certified joint crossing:** all four lower bounds are at least 960.
- **Certified non-crossing:** at least one upper bound is strictly below 960.
- **Ambiguous:** neither condition holds. It stays ambiguous.

For an originally reported first crossing t*, require a certified joint
crossing at t* and a certified non-crossing at every earlier prefix. For an
original rejection, require certified non-crossing at every one of the 8192
prefixes. Apply the same comparison to the replay's returned first crossing.
A later decline of evidence does not erase an earlier accepted crossing.

All prefixes are checked; no sparse prefix sampling is substituted. Save
classification and blocking-control arrays for all three variants, full
interval bounds at first/final/decision-neighbor prefixes, and all ambiguous
or floating-disagreement prefixes. For earlier non-crossing prefixes, save
the worst blocking upper bound/margin only when every required prefix is
certified. The full gains permit the complete interval path to be regenerated.

Any ambiguous interval, changed first crossing, changed acceptance, or resolved
floating/interval classification disagreement is reported. None is forced to
pass, rounded away, or hidden behind an approximate equality tolerance.

## Comparison with the original run

Compare every field in all 576 reporting rows, all 48 detail/decision records,
and all summaries, protocol scope fields and arguments. Floats require
identical binary64 representations; retain every mismatch with both values
and hex representations. Runtime Python/NumPy versions and elapsed time are
recorded separately rather than required to equal the earlier wall clock.
Reference and replay first crossings, endpoint evidence and acceptance are
compared explicitly through the complete decision records.

Reconstruct gains from the stored normalized losses, declared costs and bound
in the original operation order, checking bit equality. Reconstruct the
original floating evidence from gains without model fitting, and compare its
digest and complete crossing mask to the observer's captures.

Even successful agreement is a finite-witness reproducibility and numeric
decision result. It does not prove universal familywise validity of floating
implementations on other possible datasets. The original mathematical risk
statement still requires its original conditional-null and fresh-sample
assumptions. This replay adds zero worlds and zero alpha; it does not select
a new model or authorize production adoption.

## Execution, collection, and failure retention

After root publishes and verifies the replay revision, build the wrapper with:

```bash
python3 build_cloud_wrapper.py \
  --source /path/to/frozen/topology_experiment.py \
  --reference /path/to/original/results.json \
  --original-protocol /path/to/frozen/PROTOCOL.md \
  --replay-commit FULL_REVIEWED_COMMIT \
  --output /path/to/new/qualification_replay_cloud.py
```

Use the established HeptaRuntime Colab CPU profile
`public-ml-600s-work1g-art32m-v1`, timeout 600 seconds, with artifact
`qualification-replay-evidence.zip` and collection ceiling 33554432 bytes.
Select a currently ready Colab account through the private readiness record;
do not print account identifiers or credentials. Thread limits remain one,
matching the original wrapper. There is no package installation or network
access inside the scientific script.

Plan, execute, inspect and collect use the same stable request identity.
After uncertainty, inspect that identity; do not create another run or request
ID. Preserve the full failure artifact and all mismatches before cleanup.
If the artifact exceeds the collection profile, report that blocker and keep
the remote artifact; do not omit witness arrays to make it fit.

The wrapper retains input and replay source bytes, their hashes, Python/NumPy
and numeric-library configuration, all unit-test output, the replay output,
comparison report, NPZ witness index, interval reports, failure tracebacks,
and a complete artifact manifest. Resource/account receipts are kept private
or sanitized by the coordinator. Resource release is a separately checked
control-plane outcome, not inferred from successful numerical verification.

