# Stored-weight semantics for native weight-space programming

This note separates an edit's algebraic recipe, its stored floating-point words, its effective operator and its measured policy value. The accompanying exact-rational program supplies counterexamples to shortcuts at those boundaries. It does not claim an improvement on a real model.

## 1. Addition with the opposite sign is not an inverse

Let R denote BF16 round-to-nearest, ties-to-even. Take w=1 and d=1/256. The spacing immediately above 1 is 1/128. Therefore R(w+d)=1, because the addition is exactly halfway and the significand of 1 is even. But R(R(w+d)-d)=255/256, which is exactly representable immediately below 1. The original word is 0x3f80 and the final word is 0x3f7f.

An inverse based on subtracting the nominal update can corrupt a word even when the forward update changed no word. A reversible implementation must retain the actual original bytes or an equivalent exact inverse word journal. It must check the complete restored artifact, including unchanged tensors, rather than only the parameters named in the proposal.

## 2. A rank-one construction can yield a stored rank-two update

Let u=(1,257/256), and start from the zero 2-by-2 matrix. The intended update uu^T has determinant zero. All four products are exactly representable in F32. BF16 storage rounds it to

    [[1, 1],
     [1, 129/128]],

whose determinant is 1/128. Thus a rank-one formula does not imply a rank-one stored increment, even before a large network is considered.

For a general base W, the applied difference is R(W+UV^T)-W. Exact rank, intended factor count and approximation error answer different questions. The actual public VLM audit source at 7bb62e221e30d00e908bc0e9587175fddf4147c9 proves nonzero dyadic minors after storage; its independent follow-up at 9e97c422e5b1add665c78440af59667260601c6b measures explicit approximation residuals. Neither result alone identifies the agent's original construction or a behavioral benefit.

A compressed proposal may retain U,V as its recipe, but admission must reconstruct and bind the actual stored bytes with the named dtype, arithmetic order and rounding profile. An exact-rank rejection is not an adequate replacement for an effective-change budget.

## 3. A joint LoRA edit needs the complete product difference

For a fixed execution mask and no extra scale, D=BA. If both factors change,

    D_new-D_old = B dA + dB A + dB dA.

The last term is essential. Starting from A=B=0 with dA=dB=1, the linearized difference is zero while the actual difference is one. Starting from A=B=1 with dA=1 and dB=-1/2, the linearized difference is 1/2 while the actual difference is zero.

The counterpart factor must therefore be read from the same immutable source even if that factor is not edited. Simultaneous candidates require one combined view. A factor-only budget remains a storage/change constraint; an additional effective budget checks the represented operator. Neither can stand in for an independent downstream quality test.

Signed hidden permutations give an exact rational example of factor distance without operator distance: A_new=P A and B_new=B P^T for signed orthogonal P. The fixture has factor squared distance 198 and exactly zero effective squared distance. General real-valued gauge transformations need separate finite-precision treatment; the algebraic identity does not prove equal staged GPU execution.

For the inspected pocket4 code, the scorer masks and the action's first-64-column mask are part of the interpretation. A declared source hash is a binding, not independent evidence that the source is deployed. The private source audit and host observations must remain separate provenance evidence.

## 4. Keep a compound hypothesis without promoting its partial state

Consider the four subsets of two edits. Reward is one only when both are present. With cost 1/8 for each included edit, objective values are 0,-1/8,-1/8,3/4. A planner that requires strict immediate improvement from every single edit stops at the unchanged state, although the joint candidate is better.

This is a finite planning counterexample, not evidence that a specific Hepta checkpoint has two such defects. It motivates retaining a rejected partial hypothesis in an offline search frontier while restoring the execution artifact. Only a complete compound candidate passes the normal final guard and publication step. A failed partial evaluation must not silently consume live state, change the external objective, or erase the evidence needed to test an interacting correction.

The recent Bench the Weights paper reports a related behavior on deliberately injected interacting faults. Its public fixed repository 57f94f81aa6e643b6c056830aef15ddcfc738403 contains the harness, while the paper schedules the 42 problems for December 8. This note does not claim to reproduce that benchmark or its headline recovery rate.

## 5. Implications for a bounded native planner

The native contract should bind:

- one immutable checkpoint, tensor layout, dtype and source interpretation;
- a finite proposal family or explicit search budget;
- the complete actual word changes and all tensor counterparts;
- both original coordinate limits and any separately typed effective-operator limit;
- a full candidate evaluated against a frozen external objective and complete registered floors;
- exact inverse bytes, publication identity, failure state and replay semantics.

Value interactions may be non-additive. Resource usage is accounted once for each physical operation. A counterfactual improvement in a critic or a parser score is not an observed terminal gain. NDU's current specification likewise requires complete supported contributions, immutable objectives, explicit axis units and separate feasibility checks. A finite search can certify the best accepted proposal within its examined family; it cannot by that fact certify a global optimum over all neural-network parameters.

## Evidence and limits

proofs.py uses exact Fraction arithmetic and independently checks all 65,278 positive/negative adjacent BF16 midpoint cases. The saved local control result is PASS; no model is loaded, no neural forward is performed and no optimizer is used. These are mathematical and engineering controls. They do not establish quality, generalization, calibration, market profitability, a provider allocation, or production adoption.

References:
- https://arxiv.org/abs/2611.37936
- https://github.com/Rhine-AI-Lab/BenchTheWeights/tree/57f94f81aa6e643b6c056830aef15ddcfc738403
- https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5cc8d01c1dd5f5db0b0672222de42b30f725a972/docs/readiness/NDU_SYSTEM_EXECUTION.md
- https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4c4a10c5faeea9619a217045e1087e3b0e8a13c0/qualification/wsp_pocket_weight_calibration_20261202
