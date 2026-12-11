# Hepta analytic neurons: weight programming and BP-free learning

Research cutoff: 2026-12-06 (America/New_York). This is a research working note,
not a claim that a full multimodal model has been trained or that its blockers
are closed. Repository integration is owned by the parent agent.

## 1. Answer and implementation direction

Hepta's named physical/statistical parameters offer a better editing interface
than arbitrary dense network coordinates: an editor can target a drift, noise,
boundary, reset law, readout or routing connection and predict some consequences
analytically. That supports three different operations:

1. **Semantic parameter programming.** Solve an inverse operator relation for a
   desired response. The forward operator and its inverse are exact only within
   their stated model family.
2. **BP-free fitting with fixed features.** Use ridge regression, RLS or a
   constrained linear update. This learns output weights without BP; the hidden
   representation is held fixed.
3. **Reasoning-driven structural programming.** An agent writes a reusable
   program that locates mechanisms and constructs bounded edits, then compares
   actual held-out behavior. The editor's inference and experiment costs count.

These can replace meaningful parts of training today. The evidence below does
not establish replacement of general end-to-end multimodal representation
learning. Nor does it imply impossibility: recent WSP reports include installing
new computations. The research question is which structured computations can be
compiled reliably and which representations still need to be learned from data.

## 2. Latest primary evidence

| Work and status | Verified contribution | Consequence for Hepta |
|---|---|---|
| Takehi et al., **Sparks of Weight-Space Programming**, author research blog, 2026-11-02 | Direct inspection/construction/repair, including Qwen3.5-0.8B reasoning-loop repair; the math experiment has 10/25/50 forward-tool calls, each potentially batching hundreds of examples. | Treat small editable parameter count as a locality measure; it does not measure discovery cost. |
| Hu et al., **Exploring Weight-Space Programming**, arXiv:2611.09382, preprint, 2026-11-06 | 16 search trajectories, 7 benchmark families, 0.8B/9B targets; 6 searches retain the original model. | Record failed/no-change searches and independent editing seeds, not just the best candidate. |
| Li et al., **WeightCode**, arXiv:2611.25476, preprint, 2026-11-19 | Reusable editing programs; new compositions/action and image robustness; programs rerun on independently trained networks transfer better than copied numeric edits. | Retain the edit program and semantic diagnosis, not just a parameter delta. |
| Li et al., **Where Does a Weight-Editing Agent Help?**, arXiv:2611.28781, preprint, November 2026 | Blind deployment-fault repair with fixed-script and fault-free controls. Structured invertible faults and trustworthy activation references matter. | Compare the agent against an analytic repair script and include healthy cells that should remain unchanged. |
| Moreira & Lumburovska, **OpenWSP**, arXiv:2611.36676, preprint, 2026-11-26 | 152 tasks spanning reading, editing and skill teaching for 360M–1.7B models; skill teaching remains hardest for most agents. | Separate reconstruction/repair from actual capability acquisition. |
| Faro et al., **Bench the Weights**, arXiv:2611.37936, preprint, 2026-11-27 | 42 planted-bug problems over seven domains; limited time/forward-pass budget and hidden tests. | Useful mechanism-repair benchmark design; planted bugs are a different target from learning a new representation. |
| Hennara et al., **Edits Without Abilities**, arXiv:2611.39858, preprint, 2026-11-29 | Small VLM edits improve some output conventions but fail where perception is missing; a shortened-output proxy hurts private math accuracy. | Verify actual sequence behavior and perception; teacher forcing or output-length changes cannot stand in for task improvement. |
| Zenkner et al., **CoreTab**, arXiv:2612.01168, preprint, submitted 2026-12-01 | Sparse ReLU predictors constructed from tabular data; favorable accuracy/inference-time tradeoffs on 30 binary tasks. | An explicit small Hepta circuit is a plausible target for weight programming. Inference speed is distinct from construction/training speed. |

Primary URLs:

- https://rikiyat.github.io/blog/weight-space-programming/
- https://arxiv.org/html/2611.09382v1
- https://arxiv.org/html/2611.25476v1
- https://arxiv.org/abs/2611.28781
- https://arxiv.org/abs/2611.36676
- https://arxiv.org/abs/2611.37936
- https://arxiv.org/html/2611.39858v1
- https://arxiv.org/html/2612.01168v1

### Earlier methods with exact relevance

ROME and MEMIT view selected linear maps as associative memories. EMMET derives
the equality-constrained preservation/memorization variant. Their linear update
can be closed-form while localization and desired hidden-target construction
remain substantial work. Source: Gupta et al., *A Unified Framework for Model
Editing*, Findings of EMNLP 2024, https://aclanthology.org/2024.findings-emnlp.903/.

AlphaEdit projects updates away from protected activation directions. Its
practical eigenspace uses a threshold rather than a guaranteed exact nullspace;
the paper explicitly notes eigenvalues rarely equal zero. Its target-hidden-state
construction also takes optimization steps. It should not be described as
universally interference-free or wholly BP-free. Published: ICLR 2025; accessible
manuscript: https://arxiv.org/html/2410.02355v1; proceedings record:
https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html.

MEND learns to transform fine-tuning gradients with auxiliary editor networks;
it is not a gradient-free algorithm. Source: Mitchell et al., ICLR 2022,
https://arxiv.org/abs/2110.11309. HyperNetworks generate another network's weights
but their original training is end-to-end BP. Source: Ha et al., ICLR 2017,
https://research.google/pubs/hypernetworks-2/.

OS-ELM and RLS are precedents for online learning of output weights with fixed
features. This differs from learning all layers. Source: Liang et al., *IEEE
Transactions on Neural Networks*, 2006, DOI 10.1109/TNN.2006.880583,
https://ieeexplore.ieee.org/document/4012031/.

**Protocol distinction:** WeightCode's main protocol explicitly excludes solvers
on label-derived targets and iterated label-driven updates, as well as gradient
and finite-difference optimization of output objectives. The RLS and constrained
least-squares code in this note is BP-free fitting, not a reproduction of that
strict no-fitting WSP protocol.

## 3. Exact linear editing and its feasibility limit

Use columnwise samples. Let W be m-by-d, new feature keys K be d-by-n, desired
outputs V be m-by-n, and protected keys K0 be d-by-N. Let R=V-WK.

### 3.1 Minimal protected-data disturbance

With C=K0 K0^T + lambda I, lambda>0, solve

    min_D 0.5 tr(D C D^T),  subject to D K=R.

For full-column-rank K,

    D = R (K^T C^{-1} K)^{-1} K^T C^{-1}.

Derivation: the Lagrange condition gives D C = L K^T. Substitution into
D K=R gives L=R(K^T C^{-1}K)^{-1}. C is positive definite, so the objective is
strictly convex and the feasible minimizer is unique. The code uses linear
solves, not explicit inverses. This controls disturbance but does not make it
zero. Large condition numbers or post-cast residuals can invalidate a candidate.

### 3.2 Strict protected-key invariance

Let N be an orthonormal basis of ker(K0^T). Every update satisfying D K0=0 has
D=B N^T. Define A=N^T K. Then B A=R, so an exact solution exists iff

    R (I-A^+ A)=0.

The minimum-Frobenius-norm update is D=R A^+ N^T. In particular:

- A contradictory target on the same protected key is infeasible.
- Dependent new keys can be feasible if their targets obey the same dependence.
- If rank(K0)=d, the strict editable subspace is zero: nontrivial exact edits
  cannot coexist with preservation of every protected direction.
- Repeated protection consumes dimensions. Unlimited independently specified
  updates require a relaxed retention objective, added state/capacity, or a
  structured gate that changes which inputs are protected.

For a key k outside the protected span, its output change obeys

    ||D k|| <= ||D||_2 dist(k, span(K0)).

This is a useful local robustness bound, not a global task guarantee. In a
multilayer or recurrent model, changing earlier computations changes later keys.
The original key matrix must then be recomputed and the entire task rerun.

### 3.3 Approximate nullspaces

Let C0=(K0 K0^T)/N and P project onto eigenvectors with eigenvalues <= epsilon.
For D=D P,

    ||D K0||_F^2 / N = tr(D C0 D^T) <= epsilon ||D||_F^2.

This explicitly trades retention error for editable dimensions. The cutoff must
be calibrated to normalized covariance; a raw eigenvalue threshold silently
changes meaning with sample count and feature scaling.

## 4. Hepta semantic edits can be truly analytic

For a fixed boundary and constant coefficients, define x=log(V/V_b)>0 and

    dX = mu dt + sigma dB,  tau=inf{t:X_t<=0},  r>0.

The discounted first-passage transform is

    q_r(x)=E[e^{-r tau};tau<infinity]=exp(-kappa x),
    kappa=(mu+sqrt(mu^2+2r sigma^2))/sigma^2.

It solves (sigma^2/2)q''+mu q'-r q=0 with q(0)=1 and decay at infinity.
If sigma,r,x are fixed and the desired transform p lies in (0,1), then

    kappa*=-log(p)/x,
    mu*=sigma^2 kappa*/2-r/kappa*.

This is an exact drift edit for that response. It requires no gradient descent.
For negative drift the implementation evaluates kappa as
2r/(sqrt(mu^2+2r sigma^2)-mu) to avoid cancellation.

**Identifiability:** One response p at one discount rate does not identify both
mu and sigma: a continuum of parameter pairs gives the same kappa. Two distinct
discount rates r1,r2 and their slopes k1,k2 determine

    sigma^2 = 2(r1/k1-r2/k2)/(k1-k2),
    mu = sigma^2 k1/2-r1/k1,

provided k1!=k2 and sigma^2>0. Multiple target states at one r are consistent
with a single cell only if -log(p_i)/x_i is constant. An editor must reject
inconsistent target semantics rather than fit a separate hidden parameter per
evaluation sample.

The transform is not the finite-horizon event probability. Moving boundaries,
content-dependent drift/noise, resets and refractory dynamics require the
corresponding operator; replacing them by the constant-boundary formula changes
the model. Even an exact parameter edit must revalidate value, population mass,
reset stability and downstream task performance.

## 5. Fixed-feature learning without BP

For features H (d-by-n), outputs Y, and ridge lambda, the exact readout is

    W*=Y H^T (H H^T+lambda I)^{-1}.

Maintain P=(lambda I+sum h h^T)^{-1}. For a new batch X,Y define

    G=P X (I+X^T P X)^{-1},
    W_new=W+(Y-WX)G^T,
    P_new=P-G X^T P.

Without forgetting and with fixed features, this matches batch ridge regression
up to numerical rounding and is order independent. Changes to encoder weights,
drift/boundary parameters, content updates, reset laws or time discretization
change the features and invalidate the cached sufficient statistics. The code
requires a feature identity to prevent accidental reuse.

For d in the tens or hundreds this can be attractive. Dense inverse statistics
cost O(d^2) memory; batch construction costs O(n d^2+d^3), so extending the same
claim to a huge dense multimodal state is not automatic. Cholesky/square-root RLS
or low-rank sketches may be needed for long streams; sketches change the exact
objective and must be measured.

Analytic policy evaluation is also possible for small fixed-policy systems, but
solving a readout or a projected Bellman equation is not solving a nonlinear
optimal-control/free-boundary problem globally. Policy improvement and task
representation remain separate work.

## 6. Fair experiments and an end-to-end speed criterion

### Experimental arms

| Axis | Required arms |
|---|---|
| Feature family | margin/boundary only; signed flow only; Call/Put pair; same-dimensional tanh/RBF/polynomial features; learned recurrent/MLP features |
| Dynamics | constant boundary; learned boundary; moving-boundary mass transfer; reset/refractory ablation |
| Learning | exact ridge/RLS; constrained closed-form edit; fixed analytic repair script; agent-proposed semantic edit; matched-support BP; full BP; equal-norm random edit; unchanged model |
| Task | operator calibration; delayed integration with late evidence; held-out forcing law; state ambiguity; real multimodal encoder task |
| Retention | previous task; neighboring inputs; independent episode lengths; different initial states; multiple sequential edits |
| Reuse | rerun the edit program on independently trained cells; copy the numeric patch; fresh-agent search |

Use matching train/development/locked-test splits, state capacity, parameter
count, examples, total forward work, precision and hardware. Match support for
one BP comparator and total parameters for another; these answer different
questions. A dual-channel cell that doubles hidden features needs an equal-sized
feature baseline. Analytic outputs are deterministic functions of their state
and parameters, so extra channels do not create information absent from that
state; their possible benefit is inductive bias, conditioning, time handling
and computational economy. For fixed mu,sigma,r, q_r is monotone in x and already
encodes x injectively, so a second deterministic value channel needs an
empirical computational advantage, not a claim of new information.

Record all independent runs, no-change choices, failed candidates, statistical
uncertainty and negative results. Do not tune on the locked test. Teacher-forced
checks diagnose mechanisms; real rollouts determine task adoption.

### Full cost

    T_edit = T_snapshot + T_diagnosis + T_localization + T_editor_inference
             + T_forward_search + T_linear_algebra + T_validation
             + T_serialization_distribution + T_reload.

    T_BP = T_setup + T_training + T_validation + T_serialization_distribution
           + T_reload.

Measure elapsed latency, target CPU/GPU-seconds, editor-model tokens/cost, peak
memory and energy when measurable. Count failed candidates and data preparation.
Publish quality-versus-cost curves and time to a prespecified quality+retention
threshold. An update taking milliseconds after hours of diagnosis is not a
millisecond end-to-end training method.

If the same editing program is reused M times, an amortized advantage requires

    T_discovery/M + T_apply + T_validate < T_retrain

at matched quality and retention. Semantic parameter names, persistent feature
caches and reusable program transfer are the plausible Hepta advantages here.

## 7. Implemented reference and validation

`analytic_weight_edit.py` implements the linear subproblems, fixed-feature RLS,
discounted-hit drift inversion, exact tensor identity, staged stored-byte
verification and rollback. It does not mutate source arrays or adopt an edit
without a matching source identity. Rollback refuses to overwrite an intervening
candidate modification.

`test_analytic_weight_edit.py`: **12 test groups pass**. They cover constraints
and minimality; strict preservation at d=8,16,32,64; consistent/inconsistent
dependent keys; same-key conflict; exhausted protected span; empty protected set;
near-span bound; invalid inputs; RLS-vs-batch equivalence and order invariance;
351 semantic inversion grid points; source/candidate identity and byte-exact
rollback; FP16 rounded-candidate rejection.

Command: `python -m unittest -v test_analytic_weight_edit.py`.

Remaining validation before adoption in the actual repository: integrate the
existing cell feature identity and checkpoint representation; run the real
HCSN task suite; compare against equal-dimensional nonlinear features and BP;
measure the complete cost above. These reference checks validate algebra and
failure paths, not a new model's end-to-end advantage.
