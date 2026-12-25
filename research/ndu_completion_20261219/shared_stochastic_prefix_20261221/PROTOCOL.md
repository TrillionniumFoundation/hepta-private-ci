# Shared stochastic prefix: exact finite qualification protocol

Status: source-only candidate. No candidate has been imported, enumerated, compiled as a model, or run. The finite arithmetic uses only the Python standard library. This protocol authorizes no training, dataset access, model download, or native kernel execution.

## Frozen scientific question

Check the distinction between shared-prefix replicas estimating one affine request objective and actual joint deployment. Verify the full direct/score gradient, prefix-safe conditional LOO, exact conditional variance decomposition, and explicit failure examples for an unqualified baseline, correlated replicas, objective substitution, and cost amortization.

The main two-parameter finite family is Z~Bernoulli(theta), D|Z=z~Bernoulli((1+theta+phi*z)/4). It has a live theta dependence in the continuation law and an explicit theta/phi-dependent terminal return. Prefix cost is 1+z; one continuation costs 2+d. The checker obtains reference gradients from independently written conditional reward polynomials, then compares them with expanded joint-law score sums. Conditional two-outcome moments are compared with full n-replica second moments. M=((2,1),(1,3)) is fixed positive definite.

## Fixed budget

| Family | Cases | Expanded atoms |
|---|---:|---:|
| Shared single-request gradients/LOO/variance | 81 | 1512 |
| Actual two-branch joint quality | 27 | 216 |
| Deterministic continuations, random prefix | 9 | 18 |
| Correlated replicas from one common draw | 9 | 18 |
| Best-of-n or complement versus mean objective | 12 | 72 |
| Incorrect prefix cost amortization | 6 | 12 |
| Individual versus joint budget feasibility | 1 | 1 |
| Total | 145 | 1849 |

The first family uses theta,phi in {1/4,1/2,3/4}, fee in {0,1/8,1/4}, n in {2,3,4}; its atom count is 27*(8+16+32). The joint family fixes n=2. Counterexamples use theta in {1/3,1/2,2/3}; target and cost families use n=2,3. Every probability and scientific comparison is an exact Fraction. There are no statistical samples, tolerances, optimizer steps, or data labels. The 4018 saved checks comprise 3753 shared-family checks, 108 joint, 54 prefix/correlation, 60 target, 24 cost, 2 budget, and 17 count checks. Nonzero discrepancies of intentionally incorrect alternatives are expected findings, not failures of the correct formula.

## Source identity and execution gate

The five scientific files are THEORY_ZH.md, BACKEND_CONTRACT_ZH.md, exact_models.py, check_shared_prefix.py, and this protocol. After independent static review, create SOURCE_FREEZE.json with their exact byte/SHA256 identities in `sources` and the literal AST PLAN from exact_models.py in `plan`. Freeze creation must not import either Python file. Publish and byte-read-back all six files before any qualification invocation.

Only after explicit execution authorization, invoke the published checker once with `python -B check_shared_prefix.py --output <new durable output directory> --publication <fixed published commit>`. The external collector must bind the exact interpreter and command, record UTC and actual Popen.wait status, and bound the child wait to 60 seconds. On timeout it may terminate only its own child and must obtain a real final wait or record incomplete cleanup; 60 seconds is a child-wait window, not an absolute bound on all external I/O. No candidate subprocess or descendant is created by this checker.

The collector separately saves original stdout/stderr, authoritative tool replies, and all six source identities before and after. Output must not exist beforehand and must lie outside the frozen source directory. First unexpected failure stops this qualification; preserve partial atoms/checks, actual failure, and identities without changing source, relaxing a condition, deleting records, or automatically rerunning.

## Output and limits

Save all 145 group records in cases.jsonl, all 1849 expanded atoms in atoms.jsonl, each exact comparison in checks.jsonl, RESULT.json, and a byte-binding MANIFEST.json. The checker checks all five source identities plus the freeze file before and after. Its JSON `exit_code` does not substitute for the collector's actual child wait or the tool's actual outer exit. If an I/O failure prevents RESULT/manifest publication, preserve the collector streams and nonzero/unknown state; never infer pass from an incomplete file.

The first family also checks the original derivative of the full n-replica joint law for mean return, so removing cross-replica score terms is tested against a separate expression. The joint family checks a global complement term, rather than replacing it with local average quality. Each intentionally biased estimator is reported alongside the correct reference. The finite qualification supports these declared rational models; it is not a proof over arbitrary networks or a qualification of floating-point samplers, live caches, recursive NDU, or real multimodal quality.
