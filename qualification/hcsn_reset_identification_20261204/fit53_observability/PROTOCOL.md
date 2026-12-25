# Frozen protocol: actual fit53 READ laws and endpoint task identifiability

Frozen before constructing any observation matrix, computing any rank or choosing any separating belief. This is a finite-law, deterministic experiment; no new trajectories, training, model forward, owner call or blind data are admitted.

## 1. Inputs and law

The sole stochastic input is the historical `ENVIRONMENT_REFERENCE.json.gz` archived at PR #8028, head `57655b024867fc861f0d7d82a2d930265c5e69ee`. Its decoded SHA-256 must be `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7` (435016 bytes). Preserve its raw bytes. The generator has the original 31 active ascending internal nodes followed by lower and upper refractory states, with **exponential** recovery, not the new hard-refractory reset bridge. Labels are `coordinate > 0`; the active coordinate zero has label 0.

Source excerpts are not substitute contracts: archive the complete fixed-head `lib.rs`, `policy_normalized.rs`, `policy_reference.rs` and physical compiler. READ first applies the next public transition, then emits using the reliability at the due tick (current-at-due). Failure has the public state-independent probability. The qualified reference law in `policy_normalized.rs` is **exact row-normalized stored T and C, exact complements of reliability and failure**. Accordingly, convert every stored binary64 word to an exact rational, then divide by its exact rational row sum. Do not normalize in binary64 and call that exact. Record the raw row defects and largest entry change. No expm is recomputed, and no assertion of exact continuous-space or exact CTMC semigroup dynamics is made for the stored matrices.

## 2. Controlled observation interface A

One unknown initial belief p ranges over the entire 33-state simplex. A controlled experiment can prepare independent copies with this same p and select a known one-boundary READ context from the already public IID support:

- drive d in (-1,0,1);
- duration t in (0.25,0.5);
- reliability rho in (0.65,0.85);
- failure f=0.08, delay=1 boundary.

These are **12 separate single-READ conditional laws**, not 12 measurements on the same trajectory or 12 samples already available to the native policy. To encode them as one stochastic observation matrix, select each context with probability 1/12 and include the context label. Let P be the normalized archived transition, s_i=1{x_i>0}, and E_rho be the normalized-C emission `[[rho,1-rho],[1-rho,rho]] @ C` with row selected by s_i. The 36 rows of A, three per context, are

    f * 1^T / 12,
    (1-f) * (P E_rho[:,0])^T / 12,
    (1-f) * (P E_rho[:,1])^T / 12.

All public decimal settings mean their original binary64 words converted exactly to rationals, with complements formed exactly. The 1/12 design randomization is an exact rational. No numeric setting is fitted.

Define B with seven rows: the constant 1 and the six `(P(d,t) s)^T`, ordered by increasing duration then drive. When the actual decoder contrast and both reliability contrasts are nonzero and f<1, rowspan(A)=rowspan(B). Report that condition explicitly. Known law is an ideal identifiability question, not a claim that finitely many READ samples recover A p exactly.

## 3. Fixed target family

All targets are expectations of the future **endpoint** positive indicator, not ever-hit events. Two families are fixed before computation:

1. Twelve old stored table targets r=P(d,t)s, d in (-1,0,1), t in (0.25,0.5,0.75,1.5). The six t<=0.5 targets are inclusion controls. The six later durations use old public OOD table keys; they are not newly drawn OOD evaluation worlds.
2. Six original deadline6 targets for constant schedules drawn from the old IID support: r=P(d,t)^6 s, d in (-1,0,1), t in (0.25,0.5). This means six boundaries and elapsed time 6t, not a universal physical deadline at time 6. These are deterministic allowed schedules, not an evaluation of the 64 actual TRAIN policy worlds. Products use the normalized stored operator; do not replace P^6 by another stored long-time table.

No new horizon, drive, observation alphabet, reward or blind draw may be added after seeing results. All 18 targets must be reported, including inclusion or numerical failures.

## 4. Exact test and separating belief certificate

For arbitrary p in the simplex, A p uniquely determines r^T p iff r lies in rowspan([1^T;A])=rowspan(B). Prove both directions in the report. This is a statement about the declared single-READ interface, not about all native encoder features, multi-READ histories or the actual reachable TRAIN belief set.

Use binary64 pivoted QR only to propose a well-scaled set of seven state columns. Check the resulting 7x7 minor is nonzero by exact rational elimination. If it is zero, use deterministic exact left-to-right pivot columns and report the actual rank. Record B's numerical singular values and condition number as diagnostics, separately from exact rank.

Given pivot columns I, for every non-pivot j construct an exact null vector v with v_j=1, v_I=-B_I^{-1}B_j, all other entries zero. If all r^T v vanish exactly, the target is in the row space. Otherwise choose the j maximizing the **exact** ratio |r^T v|/||v||_1; ties use the smallest state index. This is a predeclared finite witness family, not a globally largest ambiguity optimization. Orient its sign so r^T v>0. Let epsilon=1/50 exactly and define

    p_plus  = (1-epsilon) * 2 max(v,0)/||v||_1 + epsilon/33,
    p_minus = (1-epsilon) * 2 max(-v,0)/||v||_1 + epsilon/33.

Check each distribution has exact mass one and positive coordinates; A p_plus = A p_minus exactly; r^T(p_plus-p_minus)>0 exactly. Archive rational pivot/witness/target gaps and readable binary64 diagnostics. Full-support beliefs are mathematical witnesses, not simulated posteriors proven reachable by original histories.

For P^6, use a shared exact denominator and integer matrix-vector powers if practical. If resource limits are hit, stop and report the target unresolved; do not silently substitute binary64 residuals for an exact non-membership certificate. The archived protocol permits no expansion to training or new data.

## 5. Gates, diagnostics and repair

Implementation gates: input/source/protocol hashes match; exact normalized row and A-column masses equal one; entries are nonnegative; coordinates match original order and zero is nonpositive; decoder/reliability contrasts are nonzero; exact rank-minor proof is valid; every inclusion control is included; every reported separator has exact mass/observation/target checks; independent checker regenerates the law and verifies every certificate without importing the producer. Scientific non-membership is a result to be measured, not a forced pass gate.

Diagnostics: report all 18 membership results, separator gaps and minimum belief mass, maximum raw normalization changes, B singular values/conditioning, exact integer size and CPU/wall time. Floating residuals are diagnostics only. There is no practical sample-efficiency or training-time gate.

A repair for one missing functional needs at least one additional independent linear statistic and can use the row r itself if it is available. Adding an actual READ at the target horizon yields a known affine function of r with nonzero contrast, but requires external observation at that later time and does not supply an early forecast for free. For a family of targets, minimal unrestricted extra dimension is rank([B;R])-rank(B); this experiment need not optimize physical acquisition schedules. No complete policy, optimality, BP replacement, full-network failure or multimodal advantage is concluded.

## 6. Output discipline

Keep the pinned input gzip and source copies, this protocol plus pre-run SHA seal, producer and independent verifier (<500 combined Python lines as a target), results, exact certificates, report and a final hash manifest. Frozen earlier bridge/transient/architecture files remain unchanged. Source copies are dependencies, not newly authored code counted toward the line target. No artifact larger than 512000 bytes is required.
