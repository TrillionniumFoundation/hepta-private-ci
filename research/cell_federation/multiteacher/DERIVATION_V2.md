# Multi-teacher trajectories, compatible Cell learning and useful work — V2

## 1. Scope

Visible user-authorized inputs, actions, tool returns, final answers and task outcomes can support online Cell learning. Increasing the number of participating users or Cells does not by itself prove increased representation capacity, predictive accuracy or net useful work. This note gives concrete conditions and obstructions. Its derivations are not an executed multi-user product experiment.

## 2. What pooled teacher imitation optimizes

Let X be a measurable observable task context with the required conditional laws, and let teacher identity J and output Y have finite alphabets. Let p_j(y|x) be the teacher output law. A student q(y|x) is a normalized conditional probability distribution, positive wherever p_mix(y|x)>0; zero values outside that support are permitted. The displayed optimal risks compare unrestricted conditional families, not two finite implemented Cells. A student that does not observe J minimizes

    R(q) = E_X sum_j p(j|X) E_{Y~p_j(.|X)}[-log q(Y|X)].

Write p_mix(y|x)=sum_j p(j|x)p_j(y|x). Then

    R(q) = H(Y|X) + E_X KL(p_mix(.|X) || q(.|X)).

An unrestricted optimum is the conditional mixture. An ideal student also observing J attains H(Y|X,J); the optimal-risk difference is

    H(Y|X)-H(Y|X,J) = I(Y;J|X) >= 0.

Conflicting teachers therefore contain information that blind pooling cannot resolve. For one input and two equally weighted deterministic teachers returning 0 and 1, respectively, the identity-blind optimum still expresses uncertainty. This is a derivation from the specified log-loss objective, not a claim that all useful knowledge must remain teacher-specific.

Teacher identity itself is not a utility label. Consider two worlds with identical observed teacher trajectories and no observed outcome or other signal that distinguishes the worlds: the first rewards action 0, the second action 1. A learner observing only those trajectories chooses action 0 with the same probability p in both worlds, so its success probabilities are p and 1-p. It cannot achieve certainty in both. An informative environment outcome or defined user acceptance channel can supply missing information; an arbitrary acceptance label is not automatically unbiased utility.

Record imitation loss, actual prequential loss, independent outcome and execution cost separately. Renaming one of these quantities global NDU does not infer the others.

## 3. Inputs and outputs do not identify original weights

For a linear head Y=W^T A, a rank-deficient feature matrix admits different W and W+Z whenever Z^T A=0. Regularization chooses a solution but does not establish that it equals the teacher's original parameters.

Networks also admit representation symmetries. For an elementwise activation and a hidden-coordinate permutation P, replacing W1 by P W1 and W2 by W2 P^-1, with corresponding bias permutations, preserves the represented function. Different architectures need not even have corresponding weight coordinates.

Behavioral imitation should therefore be defined at the observable interface. Weight merging needs its own representation, coordinate, activation, scale and objective compatibility contract.

## 4. An exactly mergeable decentralized subproblem

Fix finite-dimensional real features a=phi(x), output encoding, lambda>0 and one anchor W0, identical across a positive finite number m of workers. Every observation weight w_i is finite and nonnegative. For a finite deduplicated observation set D, let

    F_D(W)=lambda ||W-W0||_F^2
           + sum_{i in D} w_i ||y_i-W^T a_i||_2^2,
    S_D=lambda I + sum_{i in D} w_i a_i a_i^T,
    B_D=lambda W0 + sum_{i in D} w_i a_i y_i^T.

For each nonzero v, v^T S_D v=lambda||v||^2+sum_i w_i(a_i^T v)^2>0. Expanding the objective gives gradient 2(S_D W-B_D), so the unique ideal real-valued solution is W_D=S_D^-1 B_D. If the m workers hold pairwise disjoint observation sets, expansion of the finite sums gives

    S_union=sum_j S_j-(m-1)lambda I,
    B_union=sum_j B_j-(m-1)lambda W0.

Each data term appears once; the common prior must also appear exactly once. The merged ideal solution equals the centralized solution for that exact cohort. This supports gradient-free data-parallel updates of a fixed-feature quadratic head. Summing complete worker statistics without correcting the repeated prior changes the objective. Averaging their fitted W_j generally does not solve the pooled objective.

### Aggregate statistics alone cannot deduplicate overlap

Take scalar lambda=1, W0=0, a=y=w=1. Each of two workers reports S_j=2 and B_j=1. If both reports concern the same observation identity, the union solution is 1/2. If they concern two different observation identities, it is 2/3. The reported matrices are identical in the two worlds. Thus those matrices alone do not determine the deduplicated answer.

Retain appropriate observation identities, versions, validity and revocation semantics. A content digest identifies bytes; it does not by itself establish authorized provenance, occurrence of a real task or statistical independence. Whether equal content under different identities counts twice is a data-contract decision.

The algebra above does not remove numerical implementation obligations: overflow rejection, positive definiteness, scale conversion, quantization, deployed-version binding and candidate residual checks. Saving a local matrix factorization does not automatically save the complete prediction, guard, owner, logging and communication lifecycle.

## 5. Transporting statistics across a representation change

For a known invertible linear feature change a'=T a, preserve predictions with

    W'=T^-T W,  W0'=T^-T W0.

Preserving the old objective also requires the regularization matrix

    Lambda'=lambda T T^T,

rather than blindly reusing lambda I. Substituting W=T^T W' into the quadratic objective gives

    S'=T S T^T,   B'=T B,
    W'_opt=T^-T W_opt.

TT^T=I, equivalently T orthogonal, is necessary and sufficient to preserve the same lambda I. A scaled orthogonal T=cO preserves isotropic form with strength c^2 lambda. A general invertible T requires the full matrix prior lambda TT^T. For example, lambda=1, W0=0 and a=y=w=1 give W*=1/2. Under T=2, the correct prior 4 gives S'=8, B'=2 and W'=1/4, retaining prediction 1/2; incorrectly reusing prior 1 gives prediction 4/5.

This is a real-coordinate compatibility theorem. The reviewed MemoryCellRidgeEpochV1 has scalar lambda_raw, and ExactStatistics::anchored fills only its diagonal prior. There is no public arbitrary-SPD-prior transport entry point. Actual HMCELL3 features also have Q12 hidden coordinates and a fixed bias 4096. A general real T may not preserve that bias, the allowed feature range or the integer lattice. Exact feature equality, compatible units and numerical/source gates remain necessary; rounded approximate transport requires an additional error bound. Recovering an exact objective value also needs its constant term, beyond S/B.

A new nonlinear encoder, an appended feature coordinate or an unknown transformation generally cannot be handled from old S/B alone: the required new cross statistics are not identified. Original authorized observations must be re-encoded, or a separate valid transport argument supplied. The existing retained-row expansion path supports re-encoding and does not establish arbitrary-T transport.

Fast fixed-head editing and representation growth are therefore different learning operations, with different data, compute and compatibility costs.

## 6. Relevant recent primary sources

The authors label UltraEdit as a TMLR 2026 publication. In the directly reviewed author commit 4cbd796dc605dafb97777e83821a8670d3f68f17, editor/ultraedit.py explicitly invokes backward in its cross-entropy cache path, then uses hidden features, output gradients, running statistics and a linear solve to construct shifts. This is a concrete method for reducing certain editing-training or optimization overheads; it is not an example of an entirely gradient-free update pipeline. Its author-reported speed is not a reproduced Hepta lifecycle result.

Sources: [author repository](https://github.com/XiaojieGu/UltraEdit), [pinned editor](https://github.com/XiaojieGu/UltraEdit/blob/4cbd796dc605dafb97777e83821a8670d3f68f17/editor/ultraedit.py), [publication page](https://openreview.net/forum?id=GoJLp3BlRV). Direct OpenReview retrieval met a verification page; indexed abstract text and directly retrieved author code have separate provenance.

Subspace Networks, NeurIPS 2025, studies model-parallel communication through shared low-dimensional subspaces and still includes forward and backward passes. It is relevant to reducing transmitted state dimension. Its architecture and training assumptions do not establish Hepta throughput or elimination of BP.

Source: [official proceedings and paper](https://proceedings.neurips.cc/paper_files/paper/2025/hash/fff96431843f625a90c5a9a4d969ec9e-Abstract-Conference.html).

## 7. More users do not automatically create a resource surplus

If admitted user-i demand is lambda_i learning trajectories per second and contributed capacity is C_i, while complete required encoding/update/validation/synchronization/ownership work is c_i per trajectory, work conservation gives the following necessary condition when all admitted demand is served, long-run averages exist and capacity and work use one common fungible unit:

    sum_i lambda_i c_i + C_fixed <= sum_i C_i.

In a homogeneous approximation with fixed per-user demand, capacity and complete per-trajectory work, both sides grow linearly with users. User count alone does not improve per-user spare capacity. Equality is not sufficient for stable queues or bounded latency: burstiness, synchronization, stragglers and placement can require slack. CPU, GPU, memory and network are not generally interchangeable; a scalar condition is only a relaxation when separate capacities bind. Reuse, specialization and compression can reduce measured c_i; that is a further empirical hypothesis. Routing or validation costs that grow with population cannot silently remain fixed in c_i.

Each communication edge must also meet its message-rate times message-size capacity. Sparse local bounded-fanout circuits can reduce message counts, while a common representation or justified compression can reduce message size. Per-token activations and full weights need not become chain transactions; the application should commit the finite task/version/result/settlement facts it actually needs, subject to measured consensus capacity.

Scale also changes scheduling assumptions. If only one of n required scheduling blocks updates per logical transition and every block must update within each H-transition window, coverage requires H>=n; if at most b blocks update, H>=ceil(n/b). A block is not necessarily one scalar coordinate: the current feedback fixture has four two-state Cells. The dynamic tracking V2 theorem uses B=H+D. At fixed kappa, epsilon and parameter-age bound P, its sufficient limiting envelope is R=epsilon/(1-kappa)+(B+P)delta/(1-kappa)+B delta/(1-kappa)^2. Growing H reduces the sufficient drift budget at fixed R. This is a worst-case sufficient bound, not a necessary lower bound on deterioration of every trajectory. Equality at the limiting floor does not ensure a finite terminal target; initial transients must also be bounded. Parallel updates, local hierarchical circuits and appropriate clocks can change this tradeoff, but require actual scheduling and staleness evidence. Logical transition counts do not by themselves compare wall time or work.

## 8. Implementation implications

Use an authorized visible-trajectory ingress bound to its actual source and owner. Inside a fixed cohort, maintain observation identity and exact sufficient statistics, apply bounded analytical head edits and retain actual deployed chronology. Treat feature/encoder growth as a separate learning step with its own forward, gradient or alternative solver costs.

For the complete graph/model version, check common weighted gain, actual numerical error, bounded state and parameter ages, and edit drift. Birth, outgoing activation and retirement require their own functional and lifetime conditions. Independent outcomes and complete costs decide whether a change creates useful work. Consensus can consistently record these facts but does not infer their learning semantics.

HIA can implement bounded operators, fixed-point kernels, factor updates and state contracts. Its contribution requires actual correctness and cost comparisons against the same-semantics reference path. A language choice cannot supply missing provenance, predictive utility, representation capacity or generalization evidence.

## 9. Review and evidence scope

V2 incorporates the independently recorded runtime review of V1, including support/entropy conditions, nonnegative weights, same-strength prior transport, actual scalar-prior/Q12 interface limits and scheduling-block/resource qualifications. The original V1 and its review remain retained. These are mathematical deductions and interface observations, with no new teacher, solver, model or empirical trial. The identities neither authenticate a data source nor infer an independent outcome. The numerical Memory interface delegates authorization, global event identity, revocation and serving adoption to its caller.
