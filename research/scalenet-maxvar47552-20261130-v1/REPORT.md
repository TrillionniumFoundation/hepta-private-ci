# Regularized MAXVAR in the actual 47,552-word readout: complete negative result

## Result

All six new endpoints failed the frozen DEV gate. The two direct spectral
programs and their fixed-target GD32/GD128 controls were generated and evaluated
once, with every endpoint retained. The full pipeline passed its source,
input, complete-word protection, native compiler, exact replay, restoration,
and final resource checks. That engineering result is separate from model
quality. No candidate was adopted.

The direct MAXVAR program decreased the specified regularized GCCA surrogate
relative to its matched fixed-G gradient controls, while the actual original
TRAIN InfoNCE, DEV recall and DEV MRR were all worse than KEEP. This is a second
concrete objective-mismatch result after the earlier anchored self-teacher
study. It does not show that the readout family, all possible objectives, or
weight-space repair in general are incapable of improvement.

No new encoder pass, new training example, fresh statistical-confirmation
sample, or original-model gradient update occurred. Original source-defined
projection/head/ranking work was performed and counted. The earlier physical
InfoNCE32/128 endpoints were reused after full source/input/model binding;
they were not trained again.

The pre-execution specification is retained verbatim in
FROZEN_METHOD_PROOF.md. Its prospective status records the earlier freeze;
this report records the subsequent completed execution.

## Frozen comparison and complete endpoints

Each parent uses the same three aligned original TRAIN2048 pooled arrays of
width692. Center each view and fix alpha=trace(X.T X)/(2048*692), eta=2048*alpha.
Solve the regularized MAXVAR spectral problem at rank16, with unscaled
G.T G=I. The eigenvector sign rule, ridge, rank, endpoints and all source were
fixed before either fit. There was no hyperparameter scan or DEV-driven
selection.

The three new endpoints per parent are MAXVAR_DIRECT, MAXVAR_GD_32 and
MAXVAR_GD_128. KEEP, COMPILED_ORIGINAL and the two PHYSICAL_INFONCE endpoints
below are explicit reused references from the preceding completed study.
DEV acceptance requires strict recall@10 improvement and nondecreasing mean
reciprocal rank against that parent's KEEP. Held data were previously observed.

| Parent | Endpoint | TRAIN InfoNCE | DEV R10 | DEV MRR | held R10 | held MRR | DEV gate |
|---|---|---:|---:|---:|---:|---:|---|
| full | KEEP (reused) | 7.348620 | 0.029500 | 0.017454 | 0.020267 | 0.011847 | reference |
| full | COMPILED_ORIGINAL (reused) | 7.348619 | 0.029500 | 0.017454 | 0.020267 | 0.011847 | reject |
| full | MAXVAR_DIRECT | 7.512781 | 0.026833 | 0.014575 | 0.019467 | 0.011557 | reject |
| full | MAXVAR_GD_32 | 7.578327 | 0.022333 | 0.013708 | 0.016333 | 0.010077 | reject |
| full | MAXVAR_GD_128 | 7.563460 | 0.023667 | 0.013767 | 0.019267 | 0.010672 | reject |
| full | PHYSICAL_INFONCE_32 (reused) | 7.501243 | 0.017833 | 0.012300 | 0.014533 | 0.009380 | reject |
| full | PHYSICAL_INFONCE_128 (reused) | 7.397114 | 0.020833 | 0.013022 | 0.015167 | 0.009966 | reject |
| noprice | KEEP (reused) | 7.367627 | 0.030167 | 0.018021 | 0.020967 | 0.012268 | reference |
| noprice | COMPILED_ORIGINAL (reused) | 7.367627 | 0.030167 | 0.018021 | 0.020967 | 0.012268 | reject |
| noprice | MAXVAR_DIRECT | 7.554008 | 0.027833 | 0.016456 | 0.017733 | 0.011119 | reject |
| noprice | MAXVAR_GD_32 | 7.655241 | 0.024833 | 0.014544 | 0.019167 | 0.011372 | reject |
| noprice | MAXVAR_GD_128 | 7.625339 | 0.025500 | 0.014185 | 0.019000 | 0.011488 | reject |
| noprice | PHYSICAL_INFONCE_32 (reused) | 7.401461 | 0.021833 | 0.013775 | 0.017767 | 0.010654 | reject |
| noprice | PHYSICAL_INFONCE_128 (reused) | 7.369925 | 0.027000 | 0.015390 | 0.020300 | 0.012025 | reject |

The CSV retains full serialized precision and complete model SHA identities.
All three new endpoints in both parents are rejected. The direct endpoints'
small improvements over some gradient endpoints do not satisfy the original
KEEP comparison, and no endpoint was selected from the table.

## What the mathematics guarantees

For positive-trace centered views, H_j=X_j.T X_j+eta_j I is positive definite.
Eliminating the readout maps from

    sum_j ||G-X_j A_j||_F^2 + eta_j ||A_j||_F^2,  subject to G.T G=I,

gives 48-tr(G.T M G), where M=sum_j X_j H_j^(-1) X_j.T. The top16 eigenspace
therefore gives a global minimizer of this exact-real quadratic surrogate.
The P_j terms are soft projections, not idempotent projectors. With the fixed
trace-scaled eta, each normal system has exact-real condition number at most693,
and the soft projection is invariant to positive whole-view rescaling.

This use of MAXVAR follows the classical spectral formulation in
[Fu et al., ICASSP2017](https://www1.se.cuhk.edu.hk/~manchoso/papers/maxvar_cca-icassp17.pdf),
equations(2)-(3), with the isotropic ridge elimination derived in FROZEN_METHOD_PROOF.md.
The [expanded primary article](https://arxiv.org/abs/1605.09459) also studies
general regularizers; their broader nonconvex algorithms must not be confused
with the special closed form here. This is an established method applied to
a larger existing readout domain, not a claim of a new GCCA algorithm.

The theoretical optimum does not make the rounded F64 solution, native F32
program, normalized retrieval loss, or financial objective globally optimal.
Every actual stored F32 program still passed the original evaluation path.

## Spectral and solver evidence

| Parent | numerical spectral optimum formula | direct residual objective | GD32 objective | GD128 objective | cutoff gap16/17 |
|---|---:|---:|---:|---:|---:|
| full | 28.4654812495799 | 28.4654812495799 | 32.7732000492648 | 29.4115809471598 | 0.0165998084737 |
| noprice | 28.5591550715950 | 28.5591550715950 | 32.8374061970276 | 29.4949099197431 | 0.00899998627617 |

Eigensystem residual Frobenius norms were4.33e-15 and4.44e-15; orthogonality
residuals were4.74e-15 and4.24e-15. Neither cutoff triggered the frozen
near-machine-scale diagnostic flag. Ridge normal residuals across six systems
were approximately1.47e-14 to7.85e-14. These are actual numerical diagnostics,
not interval or exact optimality certificates. The complete six129-point GD
curves are retained, including zero initialization and both frozen endpoints.

The gradient comparison receives the same already computed G and the same
normal systems as the direct solves. It uses128 plain updates with the fixed
real smoothness step1/[2(trace(C)+eta)], from zero A. It isolates the final
fixed-G ridge solution. It is not a complete gradient-based GCCA algorithm and
must be charged the shared spectral construction. The existing physical
InfoNCE training is a separate, different-objective comparison in the same
47,552-word editable domain.

## The normalization floor did not explain this run

The existing evaluator's no-hook admission was preserved. For every new
program and split, one additional original head plus original normalize replay
used the just-saved chunk32 projected H. Its normalized outputs matched the
original evaluator embeddings in all1,933,824 compared F32 words. An independent
same-primitive F32 norm/division also matched. All64 projection lanes were
finite before any head evaluation.

Across120,864 actual raw-head rows, F32 row norms ranged from
0.012353037483990192 to0.24353694915771484. There were zero zero-norm rows and
zero rows at or below the original epsilon1e-7. Thus there is no observed
epsilon-clamp or near-degenerate-cutoff explanation for these failures.
This is a bounded finding about the saved runs, not a universal numerical
guarantee for other inputs.

## Physical domain and restoration

The compiler placed three16x692 affine maps in the original692x64 projection,
used the three original16x64 heads as block selectors, and represented biases
through the original3x64 centers. It edited47,552 F32 state words across five
tensors. Every other1,000,060 word in the complete30-tensor,1,047,612-word parent
remained protected. Native output placement was independently checked for all
47,552 words of each program. No width, layer, original transport operator,
normalization epsilon, or input sample was changed.

Every new model was fully saved before its quality report. After each endpoint
and each parent, the original complete state, namespace, object configuration
and RNG were restored. Earlier weak-teacher failures, physical training
endpoints, and this new family's failures remain in the evidence. No
production checkpoint or trading service was updated.

## Complete measured work and resources

The complete outer measured CPU time was26.911437704 seconds, and wall time
was37.731810128 seconds. Both parents together used6 soft-projection solves,
2 dense2048-dimensional eigendecompositions,6 direct readout solves,768
fixed-G gradient updates and6 native compilations.

Evaluation used3,804 projection calls and3,804 original head calls, each over
120,864 rows, plus3,804 additional raw-head/normalize replay calls over the same
row count. There were18 original six-direction evaluations,108 rank calls,
1,392 ranking chunks,241,728 query rows,606,994,944 score entries and6 original
full-TRAIN objective evaluations. All counts passed exact frozen expectations.
The readout generation phase diagnostics were3.721/3.183CPU seconds and
4.034/3.429wall seconds; these include each parent's shared spectral work and
both solution methods, not separate per-method timings.

The scientific process peak RSS was1,512,202,240 bytes. The proposed1GiB
generation figure was explicitly an estimate, not a gate or a measured result;
it must not be reported as satisfied. Linux self and reaped-child peak RSS
were recorded separately and are not simultaneous process-tree RSS. CPU/wall
limits and the final post-cleanup budget checks were actually enforced.

The original pooled acquisition cost remains part of the broader research
accounting:168.087931CPU seconds and118.918109932wall seconds. It was not
repeated here. The reused physical-comparator study's complete costs likewise
remain separate prior costs. No direct/GD wall-time speedup ratio is claimed.

The audited deployed cloud route accepted at most2MiB inline source and no
private input artifact attachment. One parent's raw U arrays occupy17,006,592
bytes. This study therefore used the bounded CPU fallback at the existing
private-data location; it did not publish or embed a private dataset to evade
that input boundary.

## Qualification and exact identity

Four manufactured groups passed once before actual fitting: known spectral
optima including a cutoff tie; a nonconstant view with zero predicted output;
independent Fraction ridge solutions and a128-step contraction; and invalid
input plus a deliberately interrupted durable target sink. Their complete
owner CPU/wall times were0.16474942/0.219772671 seconds, with no private model,
private data, Torch import or GPU use.

An earlier source-only staging attempt detected one missing closing
parenthesis in the control script before controls ran. That failure was
preserved and corrected before the single qualification and the single actual
study. The scientific kernel did not change after its qualification.

- Actual complete RESULT:171481bytes, SHA256
  ce7f77763024218e97fcb335a3771474e3bd57be3277c3a0223c8ea728f5d900.
- Complete outer receipt:985bytes, SHA256
  665def51b68d8fa1cf54aaf98be5f8b41f5b786bbb55ebab3503f27a588c0db9.
- Final protocol:7988bytes, SHA256
  cc2ee693717f5fc62305624982817fb222c7959c1e4125714f6360efa910f667.
- Kernel:15201bytes, SHA256
  8b7152c82aacba35f52f19a3c1a0fd4fa5c0f98c205c83cba4cb93adaf6730d4.
- Actual owner:42659bytes, SHA256
  30b75b88d311f776953334e194c0e467eeaf2d2260d01bec5bec5f1e19aa460f.
- Full safe source/proof/control review bundle is Git blob
  90d5714b366f74854d6c05398a53d07ca88c81a4 in this repository.

Complete private model arrays, pooled inputs, spectra/system arrays, all
readout/ranking evidence and successful prefixes remain in the sealed private
experiment package. This public projection contains source identities,
mathematics and complete scalar endpoints; it does not expose private weights,
features, host paths or credentials.

## Remaining scientific conclusion

Replacing the weak normalized-embedding teacher with this fixed MAXVAR
objective did not meet the original quality gate. The larger affine domain
and successful algebraic/native execution do not themselves select an
appropriate learning objective. This result rules out the six frozen
candidates for adoption; it does not establish impossibility for another
readout objective, another representation repair, or Hepta Neuron's separate
finite-graph Belief/Q/NDU problem. The next investigation returns to that
explicit decision structure rather than changing GCCA parameters using the
already observed DEV scores.
