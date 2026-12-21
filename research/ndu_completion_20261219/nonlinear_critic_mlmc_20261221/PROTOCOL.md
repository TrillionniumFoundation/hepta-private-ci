# Fixed finite qualification: conditional-gradient debiasing

SOURCE ONLY. Freeze all five scientific files, publish and review exact bytes, then authorize one bounded standard-library execution. A failed execution preserves partial records and its real exit; no automatic retry or tolerance change.

## Maps and inputs

Use Fraction and p in {1/4,1/2,3/4}. B~Bernoulli(p), Z=s+B, G=B/p, with s=1 for reciprocal/entropic and 0 otherwise. E(Z,G)=(s+p,1). For shifted Z, G uses the predictable constant score baseline c=1.

| Profile | F(m,n) | True gradient | Hessian bound M | Absolute F bound |
|---|---|---|---|---|
| affine | n | 1 | 0 | 1/p |
| quadratic | 2mn | 2p | 2 | 2/p |
| cubic | 3m²n | 3p² | 6/p+6 | 3/p |
| reciprocal | −n/m² | −1/(1+p)² | 6/p+4 | 1/p |
| entropic | −n/m | −1/(1+p) | 2/p+2 | 1/p |

The entropic case qualifies the fixed-risk-one gradient only, without a rational logarithm or general recursive critic. Convex domains are m∈[0,1] or [1,2], n∈[0,1/p]. Cubic M bounds symmetric Hessian row sums; reciprocal/entropic follow the bilinear derivative bounds. Preserve exact two-point central second/fourth moments of W.

## Levels, caps, counts

15 profile/parameter combinations, levels 0..4. Level 0 has two weighted atoms; positive level l has `(2^(l-1)+1)^2` binomial half-count atoms. Fine/coarse use the same two halves. An independent direct full-batch binomial formula evaluates each level reference; its profile formulas are separately written.

Each level saves six checks: mass, mean Z, mean G, expected difference versus consecutive direct references, second-moment bound, finite-prefix gradient-bias bound. Thus 75 level cases, 450 checks, and `15*(2+4+9+25+81)=1815` weighted atoms.

Fix r=3/8 and p_l=(1-r)r^l. Each K=0..4 saves the finite law plus explicit zero-output tail and five checks: mass including tail, correctly weighted expectation versus independent full-batch reference, bias bound, expected inner-call cost versus geometric formula, and second moment versus the infinite-estimator upper bound. Thus 75 cap cases and 375 checks. Caps reuse level atoms; they are not new independent samples.

## Four required counterexamples

1. Quadratic p=1/2: plug-in mean 2 versus true gradient 1. Check the exact pair and nonzero bias.
2. Quadratic p=1/2,K=2: omit inverse level probability. Expectation 2275/2048 versus correctly weighted capped 5/4. Check pair and inequality.
3. K=1: condition the level distribution but retain its old denominator. Expectation 96/55 versus proper capped 3/2. Check pair and inequality; proper capped itself remains biased for the infinite target.
4. Linear value map with p=1/2: independent fine/coarse means of N=4 draws each. Enumerate 5×5 count pairs, 25 atoms. Check mass1, correction mean0, correction second moment1/8 and same-sample linear antithetic identity0. The infinite-variance implication for r<1/2 is analytic from `Var(delta_l)=2p(1-p)/2^l`, not inferred from finite observations.

Total: **154 case records, 1840 atom records, 835 check records**. Weighted exact atoms are not sampled observations or confidence intervals. Keep all four negative findings.

## Outputs and boundaries

Save complete cases.jsonl, atoms.jsonl, checks.jsonl, RESULT.json and manifest. Source identities must match before/after. Failures retain partial records and FAILURE.json. Collect actual child and outer exits separately from internal passed.

No model, labels, checkpoints, NumPy, Torch, native kernel, updates, new user inputs or RNG. This qualifies fixed maps, finite levels and declared bounds; it does not execute an unbounded layer law or establish deep-recursion scaling, real multimodal quality, acceleration or global optimality.
