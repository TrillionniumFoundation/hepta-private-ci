# Feasible incremental Circuit router moments

This continuation audits exact PR #7310 source `e38ad835e161b5d1c93a2e17e969277c8c8ad5fb`. A caller still pins every restored state independently. Byte identity does not itself establish that sufficient statistics are possible for the declared observations.

## Defect and repair

The original reader accepted internally consistent, rehashed states with more resolved moment rank than declared samples; impossible small cross moments hidden by an absolute PSD tolerance; incompatible unit-bias or normalized feature energy; and strings or booleans silently converted into matrix numbers. A separate overflow control showed that infinite residual and scale could satisfy `inf <= inf`.

The repair checks finite real JSON matrices, unit bias versus retained row count, per-row normalized feature energy, zero-energy coordinates, scale-normalized Cauchy/symmetry/PSD constraints, and resolved rank at most the declared row count. A nonfinite solver error or scale is no longer accepted. These are necessary consistency constraints; they do not authenticate old observations or confer source, training, adoption, payment or FinalUse authority.

The same moment gate now runs after accumulation and before publishing successful cumulative router/state artifacts. This matters for numerical support: nonzero subnormal diagonal energies lack the relative precision required by this validator and are explicitly refused. An independent review exercised a real configured penalty of `1e-156` with the repository verifier and scripted Cells, finding an intermediate candidate that saved a state it could not later restore. The final code refuses that update before success publication, retains its original batch search, and makes no claim that arbitrary subnormal statistics are supported. Zero utilities and representable tiny/large utilities remain supported.

The declared training objective, ridge penalty, graph execution, authorization checks, original tests and experimental budgets are unchanged. Source identity changes naturally start a new epoch; states from older implementation bytes are not relabelled.

## Observed validation

- Exact original source: four focused tests produced seven failing cases. [Metadata](before.json) and [complete failure log](before.log) are retained.
- Final logic: four original batch-router tests, five original append-router tests, and eight new moment controls all passed: **17/17**, with no skips. [Metadata](after.json) and [complete log](after.log).
- Positive controls cover independent augmented least squares, prefix restoration, legitimate zero/tiny/large utilities, rank-deficient inputs, 4,096 rows, 65 feature coordinates and 32 outputs.
- [Independent candidate underflow review](underflow-review.json) retains the intermediate source identity and observation. Its failure was fixed before publication; it is not mislabelled as a failure of this final source.
- Original `just fmt` ran with the locked Ruff toolchain. All changed Python ASTs remained equal; whitespace and focused fatal-lint checks passed. Tests were not rerun after final formatting, following repository instructions. [Final identities](final-source.json) distinguish execution bytes from formatted bytes; [format record](format.json) retains the command result.
- The existing engineering workflow discovers the new test module automatically and must assess the final committed bytes.

All provider outputs in these controls are explicitly scripted; the actual repository verifier and NumPy execute. No new neural-weight training, cross-user benefit, BP replacement, end-to-end speedup, HIA circuit execution, decentralized consensus work or foundation-model qualification is inferred.
