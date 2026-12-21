# Finite recursive reach/adjoint qualification — frozen before execution

## Scope

SOURCE ONLY until root review, Git publication and exact readback. No Torch, native kernel, model, training, validation/test inputs, labels or external data. Only Python standard-library rational arithmetic. The checker must never be imported or run during source review; AST parsing and byte identities are allowed.

Five scientific sources are THEORY_ZH.md, IMPLEMENTATION_CONTRACT_ZH.md, finite_oracle.py, check_reach_adjoint.py and this protocol. SOURCE_FREEZE.json will contain exact `files` identities (`bytes`, `sha256`) and the AST-literal `plan` from check_reach_adjoint.py. The actual interpreter/standard-library contract and outer execution source must be frozen separately before launch; this draft does not claim those gates exist yet.

## Fixed finite budget

Main cases: three profiles (affine, fixed-kappa entropic, polynomial-child implicit), theta and phi independently in {1/4,1/2,3/4}: 27 cases. Each has four physical terminal paths on the specified seven-node tree, so 108 physical path atoms. Each main case records ten mathematical checks: legal positive probability, mass, hard path budget, physical resource occupation, monotone child partials, independent forward-dual versus reverse-adjoint root value witness and gradient, zero-baseline path mean, predictable-baseline path mean, baseline mean zero, and the declared profile identity. This gives 270 main checks.

The entropic root witness is exp(-V), not V; all derivatives use -Dt/t exactly. The implicit profile has an explicit rational root because its own-y term is linear. No floating transcendental or general numerical root solver is qualified. The fixed fee 1/32 applies to the affine/implicit profiles only; entropic has its own declared objective and physical costs are reported separately.

Twelve analytic counterexamples each give two checks. The first nine have two atoms each; the zero-reach boundary has one; duplicate-score has two; missing-stop-gradient has one. Therefore the final exact budget is **39 case records, 130 atom records and 294 mathematical check records**. Frozen count gates and source-identity checks are additional structural gates, not silently included in those 294.

| Counterexample | Correct quantity | Wrong substitute or exposed value |
| --- | --- | --- |
| Nonlinear terminal flattening at theta=1/3 | derivative 1/3 | mean-leaf derivative 1/2 |
| Entropic versus mean log leaf | derivative -1/3 | -1/4 |
| Physical versus sensitivity-weighted cost | 2 | 5/3 |
| Unbiased value through square | square of mean 1 | mean square 5/4 |
| Unbiased denominator through ratio | ratio of means 1 | mean ratio 4/3 |
| Correlated unbiased factors | product of means 1 | mean product 5/4 |
| Action-dependent unbiased weight times score | mean weight 1 | purported zero-mean control 1 |
| Post-action baseline on constant zero target | gradient 0 | -1 |
| Nonmonotone child sensitivity | signed derivative -1 | increasing second child decreases root |
| Zero-probability support boundary | right derivative 1 | observed-support score estimate 0 |
| Added ancestor score | derivative 1 | duplicated derivative 2 |
| Undetached adjoint surrogate | derivative 1 | 2 |

The two polynomial counterexamples use exact centered rational differences of degree-two expressions; these equal their analytic derivatives, and are not floating finite-difference approximations. Other counterexamples retain their explicit finite probabilities and all correct/wrong values. A counterexample being confirmed is a passed mathematical check, not evidence that the wrong method is valid.

## One execution and evidence

After separate authorization, use a new exclusive output directory and a fixed interpreter with `-I -S -B` plus an outer verified-source bootstrap. The outer must hash all five sources and the freeze before any scientific import. The checker checks its source freeze before evaluation and again after success. No retries, parameter tuning, support floors or profile substitutions after the first unexpected failure.

The proposed scientific window is 60 seconds, with a separate bounded cleanup wait for only the process actually created by the outer; the final exact collector and command require root review before launch. Preserve actual Popen.wait, real outer tool exit, complete stdout/stderr, timeout/exception facts, before/after byte identities and exact request. A RESULT intending exit 0 is not a substitute for actual process status.

Save complete cases.jsonl, atoms.jsonl, checks.jsonl, RESULT.json and their complete MANIFEST.json. On the first failure keep partial records, FAILURE.json and real nonzero status; never overwrite or automatically rerun the directory. Finite results support only these stated models and identities, not an unbiased scalable nonlinear critic, real multimodal quality, deployment optimality or speed.
