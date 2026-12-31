# Latest WSP evidence and reproducibility audit — 2026-12-31

## Main finding

The strongest currently actionable case for Hepta Neuron is targeted repair of an identified behavioral defect with a small, verifiable weight edit, followed by a complete end-to-end evaluation. The latest papers do not establish that an agent can generally infer and repair an arbitrary network's missing abilities from weights alone, or that direct edits generally outperform matched gradient training. Analytical structure is useful because it supplies explicit contracts, exact local oracles, and constrained edit families; it does not remove the need to test state transitions and the global NDU objective.

The latest primary sources verified in this audit are dated December 29–30. Earlier work is listed where it changes interpretation or supplies a runnable implementation. A search of December 31 material did not yield another verified primary paper that supersedes these results; this is not a claim of exhaustive indexing.

## Latest primary sources and official-code status

### 1. When Agents Can Rewrite Model Weights — revised December 29

- Paper: <https://arxiv.org/abs/2612.44245>, v2 <https://arxiv.org/html/2612.44245v2>.
- Official code: <https://github.com/Xxxxxsun/weight-space-programming>.
- Audited code commit: `83252b7120c8e219239e426214184c7df49f56b0`.

The paper compares four editors over 48 matched Qwen3.5 editing sessions. It provides evidence for behavioral control and repair, while questioning broad new-reasoning claims. Its generation control is especially relevant: an unedited model nearly matches a previously published math edit when truncated thinking responses are retried with thinking disabled. The separate EOS-row repair reduces post-answer restarts from 86.6% to 2.1% while retaining 96.6% of newly correct answers; lenient accuracy stays approximately unchanged (50.7% versus 50.5%). These are the authors' reported results, not reproduced Hepta measurements.

The release explicitly omits original session-specific fits, model weights, agent transcripts, and withheld/proprietary inputs. Its examples are synthetic. Runnable reference code and CPU smoke tests therefore establish machinery, not a reproduction of published scores.

**Closest Hepta transfer:** First-Passage/Reset termination control, preserving newly learned useful behavior while repairing a narrow failure. The analogy must be tested because Reset changes subsequent state dynamics.

### 2. Weight-Space Programming as Compilation — December 29

- Paper: <https://arxiv.org/abs/2612.46094>.
- Official code: <https://github.com/ahmedehabb/wsp-compiler>.
- Audited commit: `90f9f4aa60c087e9e13657a148a26fc40fb9c918`, December 30 07:50:44 UTC.

This work deterministically maps known program logic into network weights using compilation, splicing, fingerprinting, and pruning. It is distinct from discovering an unknown repair from an opaque checkpoint. It reports a 0.962 mean on eight WeightBench tasks; that benchmark has not been reproduced here.

**Executed audit:** the official scalar Python-to-MLP path merges strict and inclusive comparison semantics; bounded gate lowering omits a value-domain check; the default minimum-outgoing-norm splice can destroy a non-dead feature even when inserting the zero function. The full exact-oracle counterexamples, positive controls, pinned source snapshots, and raw results are in this directory. These establish specific implementation-contract failures, not failure of every compiler construction in the paper.

**Closest Hepta transfer:** native HIA compilation of analytically specified operators, conditional on explicit threshold, value-domain, precision, and spare-capacity contracts.

### 3. Evaluating Fluency and Knowledge Transfer in LLM Weight Editing / MapWSP — December 29

- Paper: <https://arxiv.org/abs/2612.45923>, full <https://arxiv.org/html/2612.45923v1>.
- A paper-specific official implementation repository was not verified; the cited OpenEvolve infrastructure is not itself a released MapWSP reproduction.

GPT-6.2 Sol edits Qwen3.5-4B/9B using maps derived from module ablations and a history of changes. Held-out WikiText-2 perplexity improves by up to 10%, but improvements do not transfer consistently to other text or reasoning tasks. Three of four MapWSP edits lose downstream accuracy. MapWSP touches more layers and substantially more weights than plain WSP.

Its map resembles a finite intervention score, such as loss after ablating a block minus baseline loss. Such scores can prioritize investigation, but they do not prove the best intervention location or end-to-end objective improvement.

**Closest Hepta transfer:** causal module probes for representation, Belief, Call/Put, and Continuation Q. Promotion must depend on independent NDU/rollout outcomes, not the diagnostic surrogate that guided the edit.

### 4. A Systematic Study into Weight-Space Programming — December 30

- Paper: <https://arxiv.org/abs/2612.48142>.
- Official repository: <https://github.com/Jiawen-Dai/Systematic-Study-WSP>.
- README checked during this audit: blob `8e2b94de15f925d39769354f8a1b2cc5e0f6696e`; only “Code coming soon.”

The study varies access to computational tools, training examples, and feedback. GPT-6.2 Astra identifies all ten CIFAR-10 class labels from a CNN by computations on its weights, without a forward pass. Strong writing programs nevertheless rely substantially on data-driven fitting and remain below backpropagation. Weights-only transfer from teacher to smaller student is also difficult.

**Closest Hepta transfer:** clearly separate weight inspection, analytic construction, data-based closed-form fitting, feedback-guided search, and gradient training. A method can avoid backpropagation while still requiring data, expensive agent search, or substantial fitting. With no released implementation, paper-result reproduction remains blocked rather than completed.

## Earlier work that matters for interpretation

| Work | Primary source and verified official repository | What it supports and what it does not establish |
|---|---|---|
| Sparks of Weight-Space Programming, November 2 | [Author research blog](https://rikiyat.github.io/blog/weight-space-programming/); [logs](https://github.com/RikiyaT/lm_understand-logs) | Establishes the agent-read/write idea and early examples. It is an exploratory research report, not a universal editing algorithm. The strong small-LLM math result needs the generation-control comparison in the December 29 paper. |
| Exploring Weight-Space Programming, November | [Project](https://wsp-scope.github.io/); [paper/repository](https://github.com/WSP-Scope/WSP-Scope-Project) | Multiple editing trajectories show substantial variance and base-retention cases. The repository inspected provides the paper, not a complete executable reproduction harness. Verify actual changed values after dtype conversion. |
| WeightCode, November 19 / revision November 26 | [Paper](https://arxiv.org/abs/2611.25476); [canonical code](https://github.com/Gen-Verse/Weight-Intelligence) | Editing programs can condition on target weights rather than copying a fixed tensor delta across checkpoints. The repository has already been studied in the Hepta research branch, so this audit did not repeat SCAN. |
| iWSP, November 13 | [Paper](https://arxiv.org/html/2611.18114v1); [code](https://github.com/csinva/weight-space-programming-autoresearch) | Interpretability-oriented agent experiments and compact descriptions are useful. Distinguish writer restrictions from evaluation: neuroscience readouts use ridge fitting. Reported agent cost exceeds $17,500 including exploratory work, so no-gradient is not zero-cost. |
| Edits Without Abilities, November 29 | [Paper](https://arxiv.org/abs/2611.39858); [code](https://github.com/misraj-ai/wsp-vlm) | Twelve runs on six VLM tasks yield real closed-form edits, but weak underlying skills remain limiting. Teacher-forced proxy gains can overstate generated-answer improvements. |
| AlphaEdit, ICLR 2025 | [Official code](https://github.com/jianghoucheng/AlphaEdit); [target computation](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) | Null-space preservation is a useful edit-design concept. The actual pipeline computes the target with Adam, backward(), and optimizer steps. A closed-form final parameter write does not make the complete method gradient-free. |

ASTRA's attribution-versus-repair distinction is also relevant: [Mind the Gaps](https://arxiv.org/html/2610.05277v1) separates fault attribution from effective edit carriers. Its forward-effect scoring and joint local solve may require repeated relinearization; they should not be presented as a globally exact one-shot cure.

## EOS reference implementation: mathematical and release boundaries

The official file is [rq2_repair/single_row_eos_patch.py](https://github.com/Xxxxxsun/weight-space-programming/blob/83252b7120c8e219239e426214184c7df49f56b0/rq2_repair/single_row_eos_patch.py), blob `b5a6ba454125d56dea770ccdc5b74a02818135a7`.

The parameter edit is

\[
W'_{head}=W_{head}+e_{EOS}v^\top.
\]

Reference fitting uses an FP64 dual ridge solve, with sample weights absorbed into the keys and targets:

\[
v=\widetilde K^\top(\widetilde K\widetilde K^\top+\lambda I)^{-1}\widetilde d.
\]

Nine earlier positions per healthy reply target zero change; the final position targets the EOS logit gap plus one, with doubled squared-error weight. The reference defaults to ridge penalty 1 and a final multiplier 1.1. It unties the output head before changing the EOS row when input and output embeddings share storage.

**Original interpretation for Hepta:** with an untied head and greedy decoding, modifying only the EOS logit preserves ordering of non-EOS logits at a fixed prefix. This does not prove rollout preservation after changing Reset: altered reset state changes all later inputs. The Hepta analogue needs three distinct checks: trigger timing, reset-state mapping, and full subsequent trajectory/objective.

Another code-review finding is that [triage_baseline.py](https://github.com/Xxxxxsun/weight-space-programming/blob/83252b7120c8e219239e426214184c7df49f56b0/rq2_repair/triage_baseline.py) selects among edited candidates and lacks a no-op candidate in that candidate list. A Hepta port should add original-checkpoint retention and mandatory acceptance gates rather than automatically promote the best of several losing edits.

## Minimal reproducibility plan, without overstating completion

| Method | Smallest meaningful reproducible artifact | Status of this audit | What is still needed for a Hepta claim |
|---|---|---|---|
| Official compiler | Fixed-commit real PyTorch execution with exact threshold, value-domain, and zero-patch oracles | **Executed locally**, with independent unpack-and-run confirmation; parent can run supplied offline script on Colab | Run its safe subset against actual Hepta tensor layout, reachable-state intervals, and accepted semantics |
| EOS reference repair | Official ridge routine against known synthetic constraints; then a local materialized GOOD/BAD pair and 13 healthy replies | Official helper functions **executed against independent exact oracles**; published outcomes **not reproduced** | Comparable failure and retention data, strict split, baseline/fallback controls, stateful rollout checks |
| MapWSP | Reconstruct specified ablation map and editor information/budget on a known target | Paper reviewed; official implementation not verified | Independently implemented reproduction must be labeled as such; compare to maps with no agent and random matched edits |
| Systematic study | Official future release or a new clearly labeled independent implementation | **Blocked by unreleased code** for exact official reproduction | Match access levels, datasets, architectures, fitting costs, and gradient baseline |
| AlphaEdit-style projection | Preservation-key matrix plus accurately classified target-fitting stage | Pipeline classification verified | Separate all-gradient-free analytic target variant from original method |

## Hepta experiment design implications

The following recommendations are deductions from the task and the evidence, not reported outcomes from any public paper:

1. **Name the defect before fitting.** A representation mismatch, wrong reset timing, swapped Call/Put semantics, uncalibrated Belief, inconsistent continuation target, and an NDU objective mismatch are different hypotheses. Each requires its own counterfactual intervention and exact/local oracle.
2. **Keep the unmodified model in every comparison.** Also retain an output/interface-only repair where applicable; otherwise an agent may spend expensive weight-search effort rediscovering a termination or threshold convention.
3. **Separate the proposal dataset from promotion evidence.** Agent-visible probes, ridge constraints, hyperparameter selection, and final evaluation must be separate. Repeated exposure to one holdout turns it into a development set.
4. **Use matched controls.** Compare analytic edit, matched-norm random/locality edit, module-only ablation, no-op, and conventional training under declared data and compute budgets. Count agent tokens and forward calls as well as optimizer steps and wall time.
5. **Check the realized tensors.** Hash the initial checkpoint, record tensor slices and dtype, verify nonzero edits after rounding, verify allowed write sets, and cold-reload the result before acceptance.
6. **Keep local validity separate from global benefit.** An exact First-Passage operator does not establish correct state representation, Bellman consistency, or higher NDU objective. Require paired rollouts with common seeds/scenarios, uncertainty intervals, failure counts, and resource costs.
7. **Rollback must be transactional.** Failed semantic, retention, or objective gates preserve the original artifact. A failed attempt is a useful falsification record, not a successful repair.

The executed compiler audit is a concrete reason to require these contracts: its local compilation and splice assumptions fail before any expensive training or trading rollout is necessary.

## Executed EOS helper qualification

The pinned official helper functions were executed through AST extraction without modification. Four independent Fraction-based primal ridge oracles, fixed-prefix EOS termination, the soft-preservation control (11/60 early logit change), and two invalid-input controls passed. The reference source, MIT license, independent runner and new raw result are retained in `eos_reference_audit/`. This is a fresh qualification after a temporary-filesystem loss; it does not recreate the lost earlier result and uses no model loads, forwards or training.
