# Public WSP record audit: paired outcomes, stopping, and repeated questions

## What was actually computed

This audit reads six complete public sample files from [openwsp/openwsp at commit 8d09276736034f6874bb40e7019247c9541a5551](https://github.com/openwsp/openwsp/tree/8d09276736034f6874bb40e7019247c9541a5551). It verifies all six full SHA256 hashes against the authors' published summary provenance, checks sample uniqueness and the shared 500-question domain, and recomputes every one of the ten paired comparisons among the five single-generation arms. It also treats the independent live editor's four generations per question as 500 question clusters.

The actual execution used the code-mode V8 runtime on 2026-12-02. It processed 4,500 existing records and made **zero model forward calls, zero gradient steps, and zero external model API calls**. Correctness comes from the authors' stored boolean labels. Answers were not independently regraded. The analysis was designed after viewing aggregate outcomes: every statistical result below is exploratory and is not a new held-out model reproduction.

This repository is distinct from [MoreiraP12/OpenWSP](https://github.com/MoreiraP12/OpenWSP/tree/e2e6ba0828730b006d80764fe922c226f7729013), the pre-release benchmark whose agent harness and 27 fine-tuned model checkpoints were not available at its observed commit. The similarly named repositories must not be merged into one evidence claim.

## Complete observed scores

| Saved arm | Questions | Generations | Correct | Accuracy | Reached normal stop | Mean output tokens |
|---|---:|---:|---:|---:|---:|---:|
| Base | 500 | 500 | 36 | 7.2% | 34 | 30,958.670 |
| Author p50c weights | 500 | 500 | 253 | 50.6% | 345 | 21,325.514 |
| Composite no-thinking control | 500 | 500 | 234 | 46.8% | 497 | 9,217.878 |
| Mechanical, same-benchmark control | 500 | 500 | 230 | 46.0% | 274 | 23,049.566 |
| Repetition penalty 1.1 | 500 | 500 | 119 | 23.8% | 122 | 27,114.094 |
| Independent live editor | 500 | 2,000 | 258 | 12.9% | 315 | 29,282.641 |

These are sample-file aggregates, not values inferred from README status prose. The pinned repository's prose still describes some work as pending while final summary JSON exists. Machine-readable completed artifacts take precedence for this audit.

## Paired evidence changes the interpretation

The author p50c model rescues 217 base failures and breaks zero base successes on these records. All 217 rescues occur in pairs where the base generation hit the token cap and the p50c generation reached a normal stop. The 34 questions on which both completed normally remain correct in both arms. The 155 questions on which both hit the cap remain wrong in both arms.

This is an exact descriptive partition of recorded outcomes. Completion is measured after the intervention. Conditioning on that variable does not identify a causal mediator, and the result does not prove that the edit added no capability. It does establish that a claim about new reasoning ability must separately address the large stopping and output-budget change.

The p50c weights exceed the composite no-thinking control by 3.8 percentage points, but the paired discordances are 72 p50c wins and 53 losses. The unadjusted exact two-sided McNemar value is 0.1070314. Failure to reject is not an equivalence result.

Against the mechanical control, p50c has 60 wins and 37 losses, a 4.6-point difference. The unadjusted exact value is 0.0249907; with all ten pairwise comparisons in the disclosed family, Holm adjustment gives **0.0749722**. Selecting only the smallest convenient comparison would overstate the evidence. Even a small adjusted value would not repair adaptive reuse of evaluation questions.

| Left → right | Fixed failures | Broken successes | Right-minus-left accuracy |
|---|---:|---:|---:|
| Base → p50c | 217 | 0 | +43.4 pp |
| Base → composite no-thinking | 204 | 6 | +39.6 pp |
| Base → mechanical | 196 | 2 | +38.8 pp |
| Base → repetition penalty | 92 | 9 | +16.6 pp |
| p50c → composite no-thinking | 53 | 72 | −3.8 pp |
| p50c → mechanical | 37 | 60 | −4.6 pp |
| p50c → repetition penalty | 7 | 141 | −26.8 pp |
| Composite no-thinking → mechanical | 62 | 66 | −0.8 pp |
| Composite no-thinking → repetition penalty | 23 | 138 | −23.0 pp |
| Mechanical → repetition penalty | 15 | 126 | −22.2 pp |

The exact rational McNemar numerators and denominators, all ten Holm-adjusted values, and all completion strata are retained in RESULT.json.

## What the public controls actually change

The pinned [controls.py](https://github.com/openwsp/openwsp/blob/8d09276736034f6874bb40e7019247c9541a5551/replications/exp8/controls.py) shows that the no-thinking control also changes temperature, top-p, and presence penalty. It is a composite decoding intervention, so its effect cannot be assigned to the thinking toggle alone.

The mechanical control derives directions using calibration material from the same MATH500 question set and borrows changed-column information from the author patch. It is not an independently selected held-out repair. It remains an informative mechanism control if these information advantages are disclosed.

A sound subsequent capability experiment needs the base checkpoint, tokenizer, input formatting, stopping rule, maximum token budget, sampler, and evaluation set pinned before candidate selection. Decoding-only, weight-only, and joint interventions should each be evaluated. Training controls require a declared information budget as well as an execution budget; equal wall time under different hardware or concurrent workloads is not a matched-compute design.

## Repeated generations are not independent questions

The independent live editor produces four generations for each of the same 500 questions. The distribution of correct generations per question is:

| Correct of four | Questions |
|---:|---:|
| 0 | 362 |
| 1 | 60 |
| 2 | 44 |
| 3 | 26 |
| 4 | 8 |

Treating the 2,000 completions as independent Bernoulli observations gives a standard error of 0.0074953. Computing sample variance across the 500 per-question accuracy means gives **0.0107912**, approximately 1.44 times larger. The latter still requires a population interpretation for the question set; the observed fixed-suite score itself has no sampling uncertainty.

For live-editor minus base, the mean of paired per-question differences is +0.057. Its descriptive cluster standard error is 0.0124624 and the normal 1.96 interval is [0.0325736, 0.0814264]. The arms use four versus one generations per question, so this does not establish equal-compute superiority or replicate the author's 50.6% score.

## Reproduce the arithmetic

Check out the exact upstream commit and run:

```sh
node run_audit.cjs /absolute/path/to/pinned-openwsp-checkout
```

The runner is offline and reads only the six declared paths. The implementation enforces the six full input SHA256 hashes, 500 identical question IDs, unique sample indices, per-question generation counts, allowed finish reasons, and token-count bounds. SHA256 is checked against empty-string and abc known vectors and the six independent author-provided file hashes.

The generic arithmetic is published with the exact output and execution receipt. The execution receipt does not invent native-process provenance or CPU accounting. No raw answers, private Hepta checkpoint, private trading records, or credentials are republished.

## Implications for Hepta Neuron

The public record evidence favors a careful separation of representation quality, terminal decision rules, numerical compatibility, and newly acquired task ability. Hepta's terminal permutation result and a pure weight edit belong in different intervention categories. Native floating-point equality and all-state value checks are stronger evidence for that finite analytical environment than a small aggregate benchmark win, but they still do not establish transfer to pocket4's ACT/ESCALATE policy.

For the ongoing study, candidate choice remains frozen before final evaluation; failed edits and failed runs remain visible; all specified comparisons are reported; exact arithmetic checks are separated from native forward checks; and NDU value requires an actual registered measurement unit and price context. These are constraints on interpretation, not substitutes for the pending model experiments.
