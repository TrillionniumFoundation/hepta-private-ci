# Hepta decentralized learning: primary-source research notes

Research cutoff: 2026-12-05 America/New_York. These are intermediate research notes for integration into the repository audit. Reported paper results are distinguished from the separate WeightCode rerun. No source establishes automatic convergence from arbitrary user traffic to a universally superior foundation model.

## Ten primary research sources

1. **WeightCode** — arXiv:2611.25476, submitted 2026-11-19, v2 2026-11-26. https://arxiv.org/abs/2611.25476 ; https://arxiv.org/html/2611.25476v2 ; official code https://github.com/Gen-Verse/WeightCode . A frozen LLM produces executable programs that inspect weights/activations and construct persistent edits within the original architecture. The main protocol excludes gradient training and finite-difference optimization, uses eight checks and independent held-out tests, and enforces retention on old conditions. Programs can remeasure compatible independently trained networks; copying numerical deltas is a different and substantially weaker transfer operation. The SCAN replay is a useful CPU-only reproducibility target. It reuses an already discovered published program, so its runtime excludes discovering that program. Preprint, not independently established general replacement of BP.

2. **Sparks of Weight-Space Programming** — authors' research post, 2026-11-02, clarification 2026-11-12. https://rikiyat.github.io/blog/weight-space-programming/ ; complete experiment logs https://github.com/RikiyaT/lm_understand-logs . Establishes direct weight inspection and modification as an emerging capability. The Qwen3.5-0.8B intervention targets reasoning loops with bounded forward-pass feedback; it does not establish general training-time superiority. The authors explicitly call WSP a concept rather than one algorithm and disclose failed raw-weight discrimination on sycophancy. Their broader WSP concept may include gradients even though the reported experiments forbid them. Treat as a research demonstration with released logs.

3. **OpenWSP** — arXiv:2611.36676, 2026-11-26. https://arxiv.org/abs/2611.36676 ; https://moreirap12.github.io/OpenWSP/ . A benchmark of 152 tasks on 360M–1.7B language models; persistent edits and skill changes are scored on hidden held-out prompts. Best reported overall improvement index is 51.0/100; skill tasks are hardest for most agents. Successful skill editing often relies on testing candidate edits with bounded forward passes. This supports a budgeted hypothesis/patch/evaluation loop, not blind edits to arbitrary unfamiliar networks. Preprint.

4. **AlphaEdit** — ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/file/29c8c615b3187ee995029284702d3f43-Paper-Conference.pdf ; https://github.com/jianghoucheng/AlphaEdit . Projects edits into a preserved-key null space to reduce interference in sequential knowledge editing. This is directly relevant to protected linear readouts and low-rank residuals. The complete original pipeline is not gradient-free: the verified official `AlphaEdit/compute_z.py` (blob `b204c90be297ed25571e563344eefab9a5f0dd9b`) uses `torch.optim.Adam`, `loss.backward()` and `opt.step()` to estimate target vectors. A finite protected key subspace is not a proof that all future out-of-distribution behavior is unchanged.

5. **Agent Lightning v1.0** — official Microsoft project, open release 2026-08, official explanation 2026-10-07. https://github.com/microsoft/agent-lightning ; https://microsoft.github.io/agent-lightning/latest/ ; https://www.microsoft.com/en-us/research/blog/agent-lightning-v1-0-a-3500-line-lightweight-agentic-rl-framework-for-training-agents-with-real-harnesses/ . Proxy-based collection keeps the actual deployed harness, tools, and context management in the training loop. This is a relevant design for opt-in teacher trajectory capture. The training engine still uses policy optimization; the framework is not a decentralized useful-contribution or provenance proof. Development documentation is explicitly labeled as such; pin implementation versions.

6. **Decoupled DiLoCo** — official DeepMind research announcement 2026-04-23. https://deepmind.google/blog/decoupled-diloco/ . Asynchronous learner islands isolate failures and allow different hardware generations in one training run. This concerns hardware/worker heterogeneity while maintaining a coherent trained model. It does not justify averaging weights from unrelated teacher architectures, and it still uses local optimization.

7. **Streaming DiLoCo in MaxText** — official Google engineering report 2026-11-19. https://developers.googleblog.com/en/distributed-llm-training-across-metros-streaming-diloco-in-maxtext/ . Fragments outer synchronization to overlap communication and reduce stalls. The relevant lesson is infrequent asynchronous exchanges of versioned updates, not WAN synchronization of every neuron event. Its measurements are from distributed training infrastructure, not adversarial permissionless consumer clients. Compare end-to-end wall time and bandwidth under the actual topology.

8. **AgentNet** — NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/9a379c1b05793d1c42dc832269834515-Abstract-Conference.html . Decentralized DAG coordination, adaptive connectivity, and retrieval-based expertise memory provide a concrete precedent for evolving agent organization. Its learning mechanism is not evidence of a newly pretrained shared foundation model. For Hepta, routing improvements and parameter-level cross-user learning must be measured separately.

9. **Proofs of Useful Work from Arbitrary Matrix Multiplication** — arXiv:2504.09971, v4 2025-11-13. https://arxiv.org/abs/2504.09971 . A proposed consensus work primitive built from arbitrary matrix multiplication with near-unit overhead relative to naive multiplication; optimal adversarial security is explicitly conjectured. Even a sound proof of the arithmetic computation does not establish that the chosen data or resulting model improvement is useful. Hepta needs an independent task-utility layer in addition to compute provenance.

10. **Proof-of-Learning is Currently More Broken Than You Think** — IEEE EuroS&P 2023. https://arxiv.org/abs/2208.03567 ; https://eurosp2023.ieee-security.org/program.html . Reproducible spoofing attacks demonstrate that checkpoint trajectories and tolerant reexecution alone do not establish robust proof of training effort. This is a specific attack on those PoL mechanisms, not an impossibility proof for all verifiable learning. Chain must bind source/candidate/evaluator/runtime identities and test replay/copy/adaptation attacks explicitly.

## Additional findings not required in the main bibliography

- IWIBench, 2026-11-05, https://arxiv.org/abs/2611.08647 and https://hcltech-robotics.github.io/iwibench/ : fresh-process patch application, pinned target, independent controls, no-op receives zero gain. Strong protocol precedent. Existing reported configurations all fail its structured-response family.
- CoreTab/CoreWSP, 2026-12-01, https://arxiv.org/abs/2612.01168 and https://arxiv.org/html/2612.01168v1 : sparse engineered ReLU tabular networks, promising inference-time tradeoff; binary classification, one editor, public-data familiarity, and smooth/high-dimensional tasks limit claims. Inference speedups are not training/discovery speedups. No code release was verified.
- Hivemind https://github.com/learning-at-home/hivemind and Petals https://github.com/bigscience-workshop/petals offer existing decentralized averaging/MoE and distributed inference/fine-tuning mechanisms. They do not supply the desired independent utility accounting.
- REA https://github.com/Luminaxiom/REA is an agent-assisted reverse-engineering/MCP tool architecture, not a weight-learning algorithm. Borrow evidence-driven inspect/patch/verify structure without citing REA as proof of no-BP capability acquisition.

## Mathematical conclusions and proposed Hepta implementation

These are explicit derivations and design proposals, not claims from the papers.

### 1. Exact decentralized fixed-feature learning

Fix a feature map phi, output dimension q, and regularization lambda > 0. Node i has X_i in R^(n_i x d), Y_i in R^(n_i x q), and nonnegative example weights represented by D_i. For the sum-loss objective

    J(W) = sum_i ||D_i^(1/2)(X_i W - Y_i)||_F^2 + lambda ||W||_F^2,

the unique optimum solves

    A = sum_i X_i^T D_i X_i,
    B = sum_i X_i^T D_i Y_i,
    (A + lambda I) W = B.

Nodes can aggregate A_i and B_i without backpropagation. This equals centralized ridge exactly up to floating-point arithmetic, provided all nodes use the same feature map, coordinate system, labels, weights, normalization and one regularizer. If the objective uses mean loss, sample counts must scale lambda consistently. Directly averaging local ridge optima generally fails because matrix inversion is nonlinear.

Each contribution must bind feature/schema/model identity, source episode identity, non-overlapping contribution IDs and sequence numbers. A duplicate must not be counted twice. Stale contributions computed with a different feature map must not silently enter the same normal equation. Statistics are not automatically private, and secure aggregation does not by itself reject poisoned contributions.

### 2. Exact protected edit of a readout

Let W0 be the old readout and K0 contain old feature rows to preserve. Let P = I - K0^dagger K0, the orthogonal projector onto the null space of K0. With new feature rows X and residual R = Y - X W0, solve

    min_Z ||X P Z - R||_F^2 + lambda ||Z||_F^2.

The resulting edit is

    DeltaW = P (P X^T X P + lambda I)^(-1) P X^T R.

Then K0 DeltaW = 0 in exact arithmetic. This is a finite-subspace preservation guarantee. It does not guarantee all old tasks remain unchanged. If X P = 0, the protected space contains the new signal and the constrained edit cannot fit it; rejection or architecture expansion is the honest result. Numerical implementation should solve the system, not explicitly invert it, and record rank threshold, condition number, finite checks and residuals.

### 3. Value learning without BP has a precise boundary

For a fixed policy and fixed features, projected Bellman evaluation can use LSTD: A = sum phi_t (phi_t - gamma phi_(t+1))^T and b = sum phi_t r_t, then solve A w = b under its conditions. It estimates a projected value function. A learned feature map, optimal-control max, free stopping boundary, topology selection, and endogenous reset state invalidate the argument that a single linear solve gives a global optimum. Galerkin systems for fixed linear differential operators share this benefit; changing the generator or QVI obstacle requires an outer learning/control procedure.

### 4. Extra deterministic channels do not create information

If value, risk, and flow are deterministic functions of the same x, sigma(x,V(x),R(x),F(x)) = sigma(x). They can still yield useful inductive bias and computational efficiency in a capacity-limited network. Compare analytic channels with the same number of ordinary nonlinear features, and intervene on whether content changes drift, noise, boundary, reward or state. A correct analytic solver with content-independent dynamics can remain useless for end-to-end decisions.

### 5. Efficient learned circuits

Use small typed latent messages with versioned semantics and local recurrent state, rather than forwarding all tokens or all neuron events through the WAN. A bounded top-k graph costs O(N k b) communication per round versus O(N^2 b) dense all-to-all for b-byte messages. This is a complexity comparison, not a measured throughput claim. Graph growth should depend on independent marginal task utility after message/time costs; add edges only when they help tasks where information is split across cells.

Required controls: no messages; fixed graph; random graph with equal edges; learned graph; delete useful messages; permute senders/content; equal model capacity, optimizer budget, bytes and wall time. Demonstrate that one cell's learned information helps another on a held-out composition, not only that a router chooses the best preexisting teacher.

### 6. Useful work should mean external improvement

Track three separate questions: was the declared computation executed; did the candidate improve held-out task utility while retaining old abilities; was that exact candidate actually adopted and used. Hashes and receipts bind identities but do not establish truth of task scores. A reward proposal should discount duplicate source data and duplicated candidate deltas, and derive credit from frozen baseline/candidate paired evaluations with uncertainty and selection multiplicity accounted for. Repeated use of one public holdout lets an adaptive editor overfit it; freeze a final independent evaluation before selection.

### 7. Full-cost comparison

Record capture, feature extraction, diagnosis, LLM editor tokens/cost, candidate generation, all forward checks, validation, transfer, loading, rollback and final task latency, as well as actual optimizer time. Separate one-time discovery from reusable-program replay. Compare equal data and checks, equal retained capabilities, and equal wall/compute budget. RLS is a form of learning even without BP; a pretrained editor embeds prior training cost. A zero-backward-pass target update does not imply a zero-learning-cost system.

## Reproduction status

Official WeightCode SCAN reproduction completed successfully at source SHA `297c24db4b63c09a78d3552ac5f90865eaf95c9a`. Local measured new-command exact match was 0/2568 to 2563/2568, old-command exact match 996/1000 to 996/1000, and 257 of 803975 parameters changed. The canonical child tensor hash exactly matched the published hash. Replay plus full evaluation took 138.30 seconds on one CPU thread, after 73.48 seconds of downloads; no GPU or LLM/API calls. Separate-process patch application, serialization and readback also matched in 0.087 seconds. An 18 KB evidence bundle with complete hashes, manifests, driver and logs is at `/tmp/hepta-weightcode-evidence-67ad8f/` for integration by the main agent. This rerun excludes discovery cost and is not a measured speedup over BP or evidence of Hepta learning.
