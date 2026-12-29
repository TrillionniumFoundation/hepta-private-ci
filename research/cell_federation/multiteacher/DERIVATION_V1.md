# Multi-teacher trajectories, compatible Cell learning and useful work

## 1. Scope

Visible user-authorized inputs, actions, tool returns, final answers and task outcomes can support online Cell learning. Increasing the number of participating users or Cells does not by itself prove increased representation capacity, predictive accuracy or net useful work. This note gives concrete conditions and obstructions. Its derivations are not an executed multi-user product experiment.

## 2. What pooled teacher imitation optimizes

Let X be the observable task context, J the teacher identity, and p_j(y|x) its output law. A student q(y|x) that does not observe J minimizes

    R(q) = E_X sum_j p(j|X) E_{Y~p_j(.|X)}[-log q(Y|X)].

Write p_mix(y|x)=sum_j p(j|x)p_j(y|x). Then

    R(q) = H(Y|X) + E_X KL(p_mix(.|X) || q(.|X)).

An unrestricted optimum is the conditional mixture. An ideal student also observing J attains H(Y|X,J); the optimal-risk difference is

    H(Y|X)-H(Y|X,J) = I(Y;J|X) >= 0.

Conflicting teachers therefore contain information that blind pooling cannot resolve. For one input and two equally weighted deterministic teachers returning 0 and 1, respectively, the identity-blind optimum still expresses uncertainty. This is a derivation from the specified log-loss objective, not a claim that all useful knowledge must remain teacher-specific.

Teacher identity itself is not a utility label. Consider two worlds with identical observed teacher trajectories: the first rewards action 0, the second action 1. A learner observing only those trajectories receives identical information in both worlds and cannot uniformly identify their different useful actions. Independent environment outcomes or a defined user acceptance signal supply information absent from imitation alone.

Record imitation loss, actual prequential loss, independent outcome and execution cost separately. Renaming one of these quantities global NDU does not infer the others.

## 3. Inputs and outputs do not identify original weights

For a linear head Y=W^T A, a rank-deficient feature matrix admits different W and W+Z whenever Z^T A=0. Regularization chooses a solution but does not establish that it equals the teacher's original parameters.

Networks also admit representation symmetries. For an elementwise activation and a hidden-coordinate permutation P, replacing W1 by P W1 and W2 by W2 P^-1, with corresponding bias permutations, preserves the represented function. Different architectures need not even have corresponding weight coordinates.

Behavioral imitation should therefore be defined at the observable interface. Weight merging needs its own representation, coordinate, activation, scale and objective compatibility contract.

## 4. An exactly mergeable decentralized subproblem

Fix features a=phi(x), output encoding, lambda>0 and one anchor W0. For a deduplicated observation set D, let

    F_D(W)=lambda ||W-W0||_F^2
           + sum_{i in D} w_i ||y_i-W^T a_i||_2^2,
    S_D=lambda I + sum_{i in D} w_i a_i a_i^T,
    B_D=lambda W0 + sum_{i in D} w_i a_i y_i^T.

The ideal real-valued solution is W_D=S_D^-1 B_D. If m workers hold pairwise disjoint observation sets, expansion of the finite sums gives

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

Only an orthogonal T preserves the isotropic prior automatically. A new nonlinear encoder, an appended feature coordinate or an unknown transformation generally cannot be handled from old S/B alone: the required new cross statistics are not identified. Original authorized observations must be re-encoded, or a separate valid transport argument supplied.

Fast fixed-head editing and representation growth are therefore different learning operations, with different data, compute and compatibility costs.

## 6. Relevant recent primary sources

The authors label UltraEdit as a TMLR 2026 publication. In the directly reviewed author commit 4cbd796dc605dafb97777e83821a8670d3f68f17, editor/ultraedit.py explicitly invokes backward in its cross-entropy cache path, then uses hidden features, output gradients, running statistics and a linear solve to construct shifts. This is a concrete method for reducing certain editing-training or optimization overheads; it is not an example of an entirely gradient-free update pipeline. Its author-reported speed is not a reproduced Hepta lifecycle result.

Sources: [author repository](https://github.com/XiaojieGu/UltraEdit), [pinned editor](https://github.com/XiaojieGu/UltraEdit/blob/4cbd796dc605dafb97777e83821a8670d3f68f17/editor/ultraedit.py), [publication page](https://openreview.net/forum?id=GoJLp3BlRV). Direct OpenReview retrieval met a verification page; indexed abstract text and directly retrieved author code have separate provenance.

Subspace Networks, NeurIPS 2025, studies model-parallel communication through shared low-dimensional subspaces and still includes forward and backward passes. It is relevant to reducing transmitted state dimension. Its architecture and training assumptions do not establish Hepta throughput or elimination of BP.

Source: [official proceedings and paper](https://proceedings.neurips.cc/paper_files/paper/2025/hash/fff96431843f625a90c5a9a4d969ec9e-Abstract-Conference.html).

## 7. More users do not automatically create a resource surplus

If user i generates lambda_i learning trajectories per second and contributes compute capacity C_i, while complete encoding/update/validation/synchronization/ownership cost is c_i per trajectory, a necessary resource condition is

    sum_i lambda_i c_i + C_fixed <= sum_i C_i.

In a homogeneous approximation both sides grow linearly with users. User count alone does not improve per-user spare capacity. Reuse, specialization and compression can reduce measured c_i; that is a further empirical hypothesis.

Each communication edge must also meet its message-rate times message-size capacity. Sparse local bounded-fanout circuits can reduce message counts, while a common representation or justified compression can reduce message size. Per-token activations and full weights need not become chain transactions; the application should commit the finite task/version/result/settlement facts it actually needs, subject to measured consensus capacity.

Scale also changes scheduling assumptions. If only one of n coordinates updates per logical transition, fairness requires H>=n. The dynamic tracking theorem uses B=H+D; as B grows, a fixed tracking tolerance permits less per-transition map drift. Parallel updates, local hierarchical circuits and appropriately defined clocks can change this tradeoff, but require actual scheduling and staleness evidence.

## 8. Implementation implications

Use an authorized visible-trajectory ingress bound to its actual source and owner. Inside a fixed cohort, maintain observation identity and exact sufficient statistics, apply bounded analytical head edits and retain actual deployed chronology. Treat feature/encoder growth as a separate learning step with its own forward, gradient or alternative solver costs.

For the complete graph/model version, check common weighted gain, actual numerical error, bounded state and parameter ages, and edit drift. Birth, outgoing activation and retirement require their own functional and lifetime conditions. Independent outcomes and complete costs decide whether a change creates useful work. Consensus can consistently record these facts but does not infer their learning semantics.

HIA can implement bounded operators, fixed-point kernels, factor updates and state contracts. Its contribution requires actual correctness and cost comparisons against the same-semantics reference path. A language choice cannot supply missing provenance, predictive utility, representation capacity or generalization evidence.
