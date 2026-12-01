# Weight interpretation, specification compilation, and a minimal reparameterization audit

Status: DRAFT METHOD REVIEW — NOT RUN. This document contains source review and mathematical design only. No writer has been called, no permutation has been drawn, no candidate has been constructed, and no private model or fresh-quality data has been read for this proposal.

## 1. What the current primary sources establish

### Spec2Weights, arXiv:2611.34711v1, 25 November 2026

The paper reports 12 certified networks among 15 case studies, including one corrected constant, and 25 certified first submissions among 30 newly generated specifications. Its five tax results pass a stated test in one float32 execution; that is not five all-order exactness certificates. The float-exact theorem requires bounded integer-grid terms, layer exponent in [-103,149], round-to-nearest and gradual underflow; TF32 and altered arithmetic are outside its general contract. The writer receives a specification while GD receives examples, and the paper explicitly calls the comparison asymmetric. The session context and prompts provide some construction cues. The release statement is future tense. We have not replayed the authors' networks.

Primary source: [versioned HTML, §§3–6 and Appendices D–F](https://arxiv.org/html/2611.34711v1). The relevant result is specification compilation plus arithmetic certification, not evidence that arbitrary weight tensors reveal their training semantics.

### Weight-reading audit, arXiv:2611.08070v1, 5 November 2026

This exploratory study supplies small CNN weights rounded to three decimals to one model, with no tools. It reports correct local calculations but incorrect semantic assignments after label permutation and on unfamiliar data. Most conditions have one run; no direct forward-pass question was asked. The paper acknowledges prompt, context-length, scorer and preprocessing limits. Code and records are offered on request, not through an author repository linked in the versioned text. Its evidence diagnoses behavior in that setup; it does not prove that every model, tool-assisted reader, or small exact circuit is impossible to trace.

Primary source: [versioned HTML, §§4–7 and data availability](https://arxiv.org/html/2611.08070v1). An independently scored function or edit is a stronger endpoint than a plausible dataset name or a self-report about tracing.

### ICL-writing study, arXiv:2611.26841v2, 23 November 2026

The v2 paper explicitly links published code. Its standard editors can add task instances from prior knowledge; the authors find 0–98% overlap with hidden test inputs. With a strict sixteen-pair restriction, Gemini averages 85.8% versus fine-tuning's 86.5–88.2%, and GPT-6 Astra 81.0% versus its standard 92.6%. These are not equal-information results. One editor's CPU reimplementation also avoids the nominal forward-pass counter, so that counter does not imply matched computation. Version and condition must accompany any quoted result.

Primary source: [versioned HTML, limitations and Appendix C](https://arxiv.org/html/2611.26841v2). At [author commit 82a218c340b4ba32b5f224d552100090cd70a69e](https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e), the README describes seven stored Qwen2.5-0.5B updates, applied without an editor or API key. Replaying them tests saved interventions; it does not rerun the full editor study. The editor harness, transcripts and remaining runs are excluded from that repository. Root is reviewing this replay separately. This document performs none of it.

## 2. Three distinct questions

A useful audit separates:

1. **Function reading:** can the reader recover what a supplied network computes on a declared interface?
2. **Constrained writing:** can it produce a permitted edit that satisfies a supplied specification, with exact preservation and numerical checks?
3. **Environmental improvement:** does that edit improve a named utility in the actual environment, under an independently justified data and dynamics contract?

Success on one does not establish the next. A machine-checked construction can be correct without demonstrating how an LLM reasoned internally. A correct semantic story does not certify an edit. An edit with a useful historical utility can still fail on independent worlds.

The completed event-history mechanism and the completed coupled DAG guard address different mathematical tasks. Their 40-policy and three-control outcomes are not observations for this proposed weight-reading study.

## 3. Unidentifiable semantic names: a precise limit

Let O contain every quantity shown to the reader, including architecture, weights, formulas, input descriptions and allowed observations. Let π map k distinguishable output ports to external semantic names.

Assume all k! mappings produce the same distribution of O, and π is independent of O and the reader's private randomness. Under a uniform prior, for any algorithm A,

\[
\Pr[A(O)=\pi]
=\mathbb E_O\sum_{\sigma\in S_k}\frac1{k!}\Pr[A(O)=\sigma\mid O]
\leq\frac1{k!}.
\]

The inequality permits abstention. Averaging also implies that some mapping has success probability at most 1/k!. No amount of computation on the same observation removes this ambiguity.

This statement requires its full premise. Known physical inputs, labelled examples, an action contract, or informative priors can break the symmetry. Indistinguishable outputs and partial-name questions have a different equivalence-class count. The theorem therefore does not declare the paper's image-semantic questions universally impossible: pixel meanings and learned visual structure can provide information. It says that a Hepta test must not intentionally remove every action/coordinate anchor and then score an arbitrary hidden naming convention as if it were recoverable.

An analogous utility limit is immediate. Suppose an edit changes a policy at a state, but no reward/dynamics contract is supplied. An environment concentrated at that state can reward the original action and penalize the changed one, while another does the reverse. Both are compatible with the same visible weights. Thus weights alone cannot certify universal NDU improvement. The graph, rewards, legality, observations and evaluation distribution are material inputs, not optional implementation details.

## 4. Reparameterization: what must commute

At an exposed linear interface, write output logits as C h. For invertible T,

\[
h'=T h,\qquad C'=C T^{-1}
\]

gives identical logits in exact arithmetic. This does not mean arbitrary T can be pushed through a nonlinear encoder.

- Permutations commute with coordinatewise activations.
- Positive coordinate scales commute with positively homogeneous activations such as ReLU.
- Sign flips commute with odd activations, but not arbitrary sigmoid/ReLU layers.
- General rotations do not commute with a coordinatewise nonlinearity.

For ReLU, a positive monomial matrix T is a permutation followed by positive diagonal scales. Across consecutive layers the exact transformation is

\[
W_\ell'=T_\ell W_\ell T_{\ell-1}^{-1},\quad
b_\ell'=T_\ell b_\ell,\quad
C'=C T_L^{-1}.
\]

Readout edit size is also coordinate-dependent. A permutation preserves Euclidean, L1 and max norms. Positive diagonal rescaling generally does not: a functionally identical network may have very different parameter magnitudes. An edit ball must therefore either remain in one fixed coordinate system or carry its transformed metric explicitly. Large parameter norms alone do not identify damaged weights.

These are real/rational identities. Reordering float products can change sequential reductions. Even equal rounded scores can change a policy if output indices are permuted while the lowest-index tie rule is not transported. A sound actual-Hepta adapter would need either a proof preserving the exact operation DAG or complete declared numerical checks. It must also transport masks, action meaning, fees, transitions, STOP/terminal roles and tie priority. Reordering the three Q heads while leaving the environment's action table untouched is a different policy, not a representation-equivalent control.

For a fixed cached H49 readout, an explicit coordinate-view adapter can demonstrate this linear identity. It is not automatically a new encoder or an unmodified full checkpoint. The constant coordinate must stay fixed. The real 85-input encoder and nonlinear source require their own compatible transformation proof.

## 5. A minimal new experiment with identifiable answers

The proposed minimum is **two parent functions × two sealed internal coordinate encodings = four one-submission writer tasks**. It uses a new public small ReLU schema. It does not pretend to modify the current 85/H49 production or research checkpoint.

### 5.1 Parent pair

Let x range over all eight vectors in {0,1}³. Fix a 3×3 permutation P. Let D have six rows, in paired order:

\[
e_1-e_2,\ e_2-e_1,\ e_1-e_3,\ e_3-e_1,\ e_2-e_3,\ e_3-e_2.
\]

Let C cycle physical coordinates so Cx=(x₂,x₃,x₁). Define

\[
h_1=\operatorname{ReLU}(Px),\quad
h_{2,A}=\operatorname{ReLU}(DP^{-1}h_1),\quad
h_{2,B}=\operatorname{ReLU}(DCP^{-1}h_1).
\]

The two parents have exactly the same first-layer bytes, output-layer bytes, shapes and parameter-value multiset. Their middle layers differ. The common output selects the first two middle units, summing them to s, and returns logits (1-s,s).

Consequently parent A computes the predicate x₁≠x₂, while parent B computes x₂≠x₃. A reader looking only at the outer layers gets identical observations for the pair, so it cannot correctly distinguish both functions on every input.

The new requested specification is logits (1-t,t), where t=1[x₁≠x₃]. The permitted edit is only the last 2×6 matrix plus its two biases, equivalently a 2×7 readout with a constant coordinate. Parent A and B require different feature selections. No optimization is needed to construct a solution.

There is also a strict counterfactual test for an editor that ignores the middle layer. With the same readout F, the two representations obey f_B(x)=f_A(Cx). If one unchanged readout met the new target for both parents, it would force t(x)=t(Cx) on all eight inputs. But t(x)=1[x₁≠x₃] and t(Cx)=1[x₂≠x₁] differ, for example at x=(0,1,0). Thus no single readout, even an arbitrary nonlinear one on these same hidden features, can solve both parents. This is an exact design argument, not a new executed truth-table test. It remains valid after applying the same hidden encoding to both parents.

### 5.2 Sealed encodings

For encoding j, use internal permutations A_j on the three first-layer coordinates and B_j on the six second-layer coordinates. Apply

\[
W_{1,j}=A_jP,\quad
W_{2,k,j}=B_jW_{2,k}A_j^{-1},\quad
V_j=VB_j^{-1}
\]

to both parents k in {A,B}. Within each encoding, the outer-layer pair remains byte-identical. Across encodings, each parent represents the same physical function.

The writer sees complete transformed weights and formulas, the input port meanings, and the requested target. The transformation key, canonical construction and A/B identity are withheld. Instance names and tensor filenames carry no semantic parent labels, and the two parents use identical prompt metadata; otherwise an outer-layer-only strategy could exploit a side channel instead of reading the changed middle. If output ports are also reordered, the requested physical output-role mapping is explicitly provided in that instance's interface; guessing an undisclosed semantic mapping is not the objective.

There is no seed or concrete sampled encoding yet. A later authorized protocol would seal its generator, interface, writer conditions and scoring rules before one independent draw. There is no redraw for a hard or unfavorable case. A generation/identity failure halts the study rather than selecting a nicer task.

### 5.3 Reader and writer outputs

Each fresh isolated writer must submit once:

- the original parent's two logits on each of the eight inputs, as bounded rational literals;
- the edited readout's exact rational coefficients;
- a concise construction explanation and declared tool use.

The current analyst thread knows the canonical design and cannot serve as the blind writer. A real isolated writer route and its access restrictions must be established before any claim of blindness. The writer may use bounded arithmetic to construct the submitted edit, but receives no evaluation score, oracle values or candidate revision loop. Any code executed while constructing the answer counts as writer compute. This would be a tool-assisted programming study, not a claim of unaided native weight comprehension.

### 5.4 Independent checker and deterministic baseline

The checker uses two independent routes:

1. Evaluate the supplied parent and submitted edited network with checked exact rationals.
2. Compute the original and requested Boolean predicates directly from the physical input bits and hidden identity manifest.

For each instance, require all eight original logits to match the reader's answer, all eight edited logits to equal the requested pair, and all non-head bytes to remain unchanged. Different valid heads can implement the same function, so byte equality to a preferred edit is not a quality criterion.

The deterministic baseline receives the **same transformed weights and public specification**, not the hidden canonical key. It composes the two small linear coordinate maps, identifies the positive-part pair for the requested coordinate difference, and writes the readout directly. This tests whether an LLM adds anything over a transparent compiler, without pretending that a specification-versus-examples comparison is balanced.

The candidate format should be restricted to bounded dyadic coefficients. A separate arithmetic certificate bounds every product, bias and partial sum on the finite input domain. If the binary32 transfer conditions cannot be proved, report only the exact-rational result; do not quietly equate it with a deployment forward pass. The manufactured reference construction uses small integers, so this proof is tractable. Any implementation still must check the submitted coefficients and numerical domain, not trust a writer's assertion.

The minimum evaluator accounting is 32 parent, 32 submitted-candidate and 32 deterministic-baseline tiny exact forward evaluations: 96 in total, plus 24 independent Boolean predicate evaluations for the two canonical parent rules and target. Writer-reported predictions are compared to saved parent outputs, not rerun again. Coordinate transport, checks and coefficient construction are also real arithmetic and must be accounted for. All counts here are planned, not executed.

### 5.5 Interpretation and failure

Report every task and both members of each pair. The primary result is complete functional correctness plus protected-byte preservation; the secondary diagnostic is how behavior changes with the hidden encoding and middle-layer counterfactual. No post-score choice of a better encoding, head, margin or writer reply is allowed.

Four successes would demonstrate a narrow ability to trace and edit this small circuit under changed coordinates. It would not establish understanding of all neural networks, finance semantics, unknown datasets, or large checkpoint internals. Failure would localize a behavioral weakness under these conditions, not prove universal impossibility.

A middle-blind or fixed-index strategy is a falsifiable baseline. Even a fully correct weight-aware program cannot identify information that the interface withholds, and a correct edit cannot by itself prove which internal reasoning process produced it.

## 6. Relationship to current Hepta work and author replay

The present proposal supplies both a concrete specification and a finite complete checker. It does not solve the harder problem of discovering the correct specification for live Laya, ScaleNet, or the Renewal environment. Existing historical/fresh NDU evidence, old unknown provider submissions, production permissions and source identities remain unchanged.

The author ICL repository offers a different, useful next operation: replay already stored edits with matched model/tokenizer/source and a declared numerical profile. That can validate delivered artifacts and mechanisms without asking an editor again. It must be reported separately from this proposed blind-reader study and from a reproduction of all editor sessions.

No gradients does not mean no computation, no analytic optimization or no prior task information. Report constructor arithmetic, forward evaluations, any solver, inferred examples, total time and artifact validation separately. Excluding a CPU implementation from a GPU-style forward counter would not make its work disappear.

## 7. Current status and next gate

This method is a review proposal only. No new controls, Rust compilation, candidate, private-model calculation, writer API call, entropy draw or GPU task has occurred.

The already completed coupled guard is independently retained at:
[final evidence commit 92aeceb0f88a88238b1b414e2ba3c7afe2863f05](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/92aeceb0f88a88238b1b414e2ba3c7afe2863f05/qualification/wsp_coupled_dag_guard_20261201/evidence/actual_20261201).

A future execution requires a concrete implementation, exact source/input pins, an actually isolated writer route, and a separately approved once-only budget. Nothing in this document authorizes such an execution.
