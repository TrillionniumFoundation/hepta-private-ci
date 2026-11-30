# Independent replay of the released verification-repair counterexample

This bounded reproduction targets Dennis Gross's *Weight-Space Programming of Policies and Their Verification via Model Checking*, [arXiv:2611.11604v1](https://arxiv.org/html/2611.11604v1), using the author's [immutable source commit](https://github.com/LAVA-LAB/COOL-MC/tree/4788369830edb55a2bed65ca9126dab53d3b4139). It replays the three released networks from the Transporter safety task, DeepSeek seed 2. The paper reports that action-dataset repair raised accuracy while breaking the sequential property, and that model-checking feedback repaired the property. The independent original replay has now completed: the exact probabilities were one, zero and one, respectively. Dataset accuracy remains author-reported and was not recomputed.

The case and all three stages are fixed before execution: `wsp_step1.json`, `wsp_step2.json`, and `wsp_best.json`. This is an independent check of saved policies, not a new LLM generation run, a new training run, or a claim about Hepta model quality. The selected case is the paper's published counterexample; it was not sampled as an unbiased estimate of the method's success rate. Dataset accuracy is not recomputed here.

## Reproduction method

The verifier reads the original PRISM model through a deliberately restricted parser. It preserves guards, simultaneous assignments, all sixteen positive-probability DROP outcomes, constant pickup/drop locations, and the zero-fuel gas-station behavior. The property is the original until property: complete two jobs while never carrying a passenger with fuel below four before success. Reward expressions are irrelevant to this probability property and are not used. This is not a general PRISM or PCTL implementation.

The feature order comes from the author's original self-check log and is checked against the ten declared features. Actions preserve the original alphabetical order, lowest-index argmax ties, and substitution of the first available action when the network selects a disabled action. The released arrays are converted to the same F32 weights used by the author's loader. No author Python is executed and neither Torch nor Storm is imported.

Each network first receives a sufficient exactness certificate. Its F32 coefficients lie on a small dyadic grid. At every layer, the sum of the absolute scaled products and bias is bounded over the complete declared input domain. When that integer bound is at most 2^24, all binary32 products and partial sums are exactly representable, including any addition order or fused multiply-add. Every replayed layer is additionally compared with ordinary NumPy F32 evaluation. This certifies the decision arithmetic under ordinary IEEE binary32 operations; it does not cover TF32, other approximate matrix modes, or arbitrary networks.

The verifier enumerates the entire positive-probability state graph induced by each saved policy until the property is decided. Random branching only occurs at DROP and strictly increases the completed-job count. At a fixed job count, the policy dynamics are deterministic. A repeated state therefore proves a closed deterministic cycle, whose least probability of eventual success is zero. Branch probabilities and the final property result use exact rational arithmetic. The graph, logits, closed-cycle witness, circuit bounds and work counters are retained for every completed stage.

## Scope and controls

Four initial controls passed: the original PRISM's boundary semantics, exact circuit comparison with an independent Fraction calculation, a probabilistic branch into a closed cycle, and complete-input refusal before network evaluation. A subsequent narrow reporting correction prevents a failed input check from claiming that author weights were replayed; its targeted control passed. Both original logs remain available. The first oversized source-staging request was rejected before process creation and is also retained. No scientific execution is implied by these controls.

All source inputs have complete byte counts and SHA-256 commitments in `PROTOCOL.json`. The original author code and checkpoints are not republished in this directory; obtain the exact listed files from the immutable author commit under a local `vendor/` directory. The source must match every commitment before any network call. The caller runs the one bounded attempt in a fresh process with NumPy 2.3.5, retains full stdout/stderr, waits for the child, and records its actual CPU and wall costs.

```sh
python -B reproduce.py vendor PROTOCOL.json ORIGINAL_ATTEMPT_OUTPUT
```

No output directory may already exist. A failed attempt remains a failed attempt. An independently checked property on this finite public model is not evidence that a real-world model or a Hepta checkpoint improved. Its relevance to Hepta's NDU work is methodological: evaluate the induced decision process and preserve failing counterexamples, because aggregate local prediction accuracy alone cannot certify the global objective.

## Actual original replay

The one original attempt exited zero and the known child was reaped. It enumerated 660 states and made 628 complete network calls across the three released policies, with 1,884 affine-layer checks. The initial and final policies each had exact probability one (252 states, 236 evaluations each). The intervening policy had exact probability zero (156 states/evaluations) and sixteen closed fuel-exhausted states. Complete graphs and original stdout/stderr are retained under `evidence/original_replay/`. The scientific body used 0.202304568 CPU seconds; the enclosing process recorded 0.28842 waited-child CPU seconds and 0.3055497899913462 wall seconds through reaping and input recheck. These intervals overlap and must not be added. All eighteen original inputs remained byte-identical. There was no GPU allocation, gradient, or LLM API call.

## Prespecified one-bias follow-up

`repair_dead_unit.py` is a new, separate experiment on the already published failing policy. The GPT assistant derived one bias edit from the complete counterexample graph and exact coefficient rows: second hidden layer unit 26, bias -2 to -1. `REPAIR_THEORY.md` gives the algebra and its deliberately narrow minimality claim. `REPAIR_PROTOCOL.json` freezes this single candidate before full candidate verification. The original three-policy replay is not repeated.

The follow-up reconstructs the network from all 1,606 actual candidate F32 words, verifies the original finite-state property, and applies the inverse to an owned local clone even after a successful verification. The candidate arrays remain local; published evidence contains the delta, complete hashes and independently derived verification graph. No current Hepta checkpoint or traditional-training baseline is involved. At this source-freeze revision the candidate has not yet been evaluated; later actual evidence must establish its result.
