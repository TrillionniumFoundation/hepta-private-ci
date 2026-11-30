# Actual neural execution of the multi-Cell statistics merge

Source base: `7c85a33292d97e74d63d0490f4a32bc4641e1263`.
Implementation: router merge #7528 and bundle merge #7529, ending at
`a714af6971c757cb56e0dfbcb0922e9019655b2b`.
This is a retained development execution, not a learning benchmark or release
qualification. All examples and model files are disclosed authored fixtures.

## What actually ran

Six fresh child processes executed two independent one-row fits, statistics
merge, cold merged-bundle prediction, an original append operation using a third
row, and cold appended-bundle prediction. The two source fits ran concurrently;
append and the first prediction also ran concurrently after merge. All six
returned exit zero. There were **24 actual neural generations and ten model
loads**. The merge itself loaded no model and made no forward call; attempting
to construct a model through its loader would raise. The append regenerated
only its new row's four graph-search calls.

The original Torch/Transformers/PEFT loading, native-chat rendering, graph
execution, generation, retained-trace check and Predictor were used. The loader
wrapper records the real calls and delegates to the original implementation; it
does not supply scripted answers. Each retained tiny Cell has 1,224 parameter
elements. Its original material bytes and every cold-load parameter digest
remained identical. The trained parameters are the router's **18 coefficients**.

Declared installed runtime files were copied into an isolated owned directory
and bound through the existing runtime-artifact verifier: **17,923 files,
866,088,936 bytes**. Actual versions were NumPy 2.2.6, Torch 2.9.1+cpu,
Transformers 4.57.3, PEFT 0.18.0, Tokenizers 0.22.2 and Safetensors 0.8.0.
This differs from earlier ROG and hosted-CI environments. The declaration is
explicitly not a complete transitive import/native-library/OS closure.

## Numerical and behavioral result

An independent post-run verifier recomputed lexical features from the disclosed
prompts and utilities from each actual retained graph result and its costs. It
used SVD augmented least squares, not the implementation's normal-equation solve.

| Check | Merged state | State after original append |
| --- | ---: | ---: |
| Cumulative training rows | 2 | 3 |
| Router coefficients | 18 | 18 |
| Maximum coefficient difference from independent solve | 2.7756e-16 | 1.6653e-16 |
| Gram, cross and output-moment differences | 0 | 0 |

The merged and appended cold predictors both returned `train → 1`, `keep → 0`
and `later → 1`. All three authored targets in this run are `1`, so **the known
`keep` failure remains**. These prompts were already inspected in an earlier
diagnostic, and two/three rows are directly fitted. There are **zero held-out
samples**. Two correct outputs out of three are not a generalization estimate.
The earlier fixture's retention task used a different `keep` target; this run
does not claim that retention evaluation was repeated or improved.

## Measured cost

| Scope | Observed time or bytes |
| --- | ---: |
| Matrix sum and solve inside router merge | 0.000260 s wall |
| Complete inner router merge body | 0.002385 s wall |
| Bundle merge body, including actual material verification and writes | 14.842578 s wall |
| Complete cold merge child observed by parent | 15.105651 s wall |
| All six cold child stages, with declared concurrency | 59.893784 s wall |
| Sum of all child process CPU | 88.307828 s |
| Canonical inner-state bytes supplied to router merge | 6,884 bytes |
| Canonical retained bundle-state bytes supplied to bundle merge | 8,370,844 bytes |

These are nested scopes and must not be added. The difference between matrix
and bundle costs exposes repeated material hashing and large repeated runtime
manifests. Serialized local bytes are not network traffic measurements. The
whole wrapper includes process startups, imports, material checks, model loads,
generations, fitting and prediction; it excludes prior setup, diagnostics and
the independent oracle. It is not a comparison with BP or with previous runs.

Before this sequence, a development diagnostic made ten real generations and
ten additional hidden-state forwards; its full outputs and measured body costs
are retained. The first shared-root runtime snapshot failed because an ancestor
directory changed. It failed before a training plan or training execution was
produced. Its failure log is retained; the owned-copy setup resolved the cause
without weakening the original verifier. Package installation and preparation
costs are not fully timed, so total research cost, energy and financial cost
remain unknown.

## Evidence and reproduction boundary

`EXECUTION.tar.gz` contains every run output, the immutable model materials,
runtime byte manifest, complete source/append searches, predictions, the frozen
plan, wrapper costs, independent oracle, setup failures, prior diagnostic and
exact executed harness/module bytes. Every member was read back and matched
against its SHA-256 inventory. `RESULTS.json` is the compact index; `FILES.json`
is the complete inventory. Runtime package binaries themselves are not copied
into the archive; their original pinned inventory and actual versions are.

The four modules were executed before the repository's final formatter. Their
final published ASTs are identical and both executed and final source hashes are
retained. Result identities refer to the executed bytes, not a fictitious rerun
of the formatted files. Normal exact-head CI remains a separate obligation.

The retained harness expects the original packages and model fixture, a writable
new run directory and an isolated runtime root containing the selected installed
distributions. Set `PYTHONDONTWRITEBYTECODE=1` and put those distributions first
on `PYTHONPATH`, then use its `prepare`, `run` and independent verifier commands.
The harness is a bounded trusted-fixture experiment, not a general hostile
process-tree execution owner. The source paths and selected runtime identities
are recorded explicitly; replacing them constitutes a new execution.

This closes a numerical/persistence/inference compatibility check. It grants no
cross-user consent, producer authenticity, privacy, Byzantine resistance,
production adoption, FinalUse, useful-work reward or foundation-model capability.
