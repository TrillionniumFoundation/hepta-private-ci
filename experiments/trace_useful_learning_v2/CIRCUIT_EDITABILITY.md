# Constrained readout edits and a Cell growth criterion

Updated 2026-12-21. This fixed-feature linear-algebra result and exact rational diagnostic supply a candidate-construction rule for Hepta. They are not a trained router, a full neural-network editor, or a production adoption path.

The frozen closed-loop experiment reached the optimum of its five-bin policy class. Additional data with that same representation cannot remove the remaining 1/160 loss gap. A useful next proposal must change the available representation or policy class.

## 1. Exact conditions for a protected edit

Fix a versioned feature map, including a bias coordinate if needed. Let W0 be an o-by-d readout. Columns of K are protected features, columns of X are new features, and Y contains desired new readout values. Set E=Y-W0 X. The constraints are Delta K=0 and Delta X=E.

These constraints protect the specified values. They do not imply coverage of every old task. A fixed encoder, router and compatible recurrent state are additional assumptions in a stateful circuit.

Let P project orthogonally onto ker(K^T), B=P X, and B^+ be its Moore-Penrose pseudoinverse.

**Proposition.** A preserving edit reaching all new targets exists if and only if E=E B^+ B. When it exists, the unique minimum-Frobenius-norm edit is Delta_*=E B^+.

**Proof.** The protection constraint is equivalent to Delta=Delta P, so the target equation becomes Delta B=E. Every attainable row of E lies in the row space of B, whose projector is B^+ B. Conversely, the displayed condition and B^+ P=B^+ establish both constraints. Any other solution differs by N with N B=0. Rows of Delta_* lie in col(B), while rows of N are orthogonal to col(B). Their Frobenius inner product is zero, proving minimality and uniqueness.

Consequences:

- If rank(K)=d, then P=0. Only E=0 is compatible with exact preservation.
- If B has full column rank, any E is attainable. This requires n<=d-rank(K), but that dimension inequality alone is insufficient.
- Identical projected features with inconsistent residuals are incompatible. New shard names, Cell IDs or workers do not change that condition.
- Test the residual E, not labels Y alone: the actual parent may already satisfy the request.

For K=(1,1)^T, X=(1,0)^T, W0=(1,2) and Y=4, the edit (3,-3) changes the new output from 1 to 4 and preserves the protected output 3. If K spans both coordinates, no preserving nonzero edit exists.

These are standard projection and least-squares facts used as a Cell diagnostic, not a new general editing theorem. [AlphaEdit, ICLR 2025](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html) is a relevant primary source for null-space editing. Its [official target-latent construction](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py) uses Adam and backward. This algebra does not make that full method BP-free or establish its nonlinear targets' feasibility.

## 2. A soft analytic update

For lambda>0, minimize ||Delta X-E||_F^2+lambda||Delta||_F^2 subject to Delta K=0. The unique solution is

    Delta_lambda = E B^T (B B^T + lambda I_d)^(-1).

The unconstrained normal equation for B yields this solution. Since B=P B, the inverse preserves col(P); thus Delta_lambda=Delta_lambda P. It is feasible for the original strictly convex problem. Protected outputs remain unchanged in exact real arithmetic, while incompatible new residuals need not vanish.

Use a solve/factorization rather than form an inverse. With an orthonormal basis Q of ker(K^T), set Delta=U Q^T and Z=Q^T X. If r=rank(K), forming the reduced Gram matrix costs O(n(d-r)^2), and dense factorization costs O((d-r)^3), before output solves and multiplications. Constructing Q, obtaining targets and qualifying candidates also cost resources.

This is a BP-free update for a specified quadratic readout objective. It does not learn the encoder, task context or circuit. The earlier ridge/L-BFGS comparison remains a negative result for a total training-time advantage.

## 3. Q24 storage changes the guarantee

Suppose W0 is exactly representable and exact W1 is rounded to nearest Q24, scale S=2^24. At each output coordinate,

    |(round_S(W1)-W1) z| <= ||z||_1/(2S).

At a protected feature z, if the old unique argmax logit's margin exceeds ||z||_1/S, rounding alone cannot change its action. Add any projector/solver error separately. Saturation, different inference arithmetic, routing and state changes are outside this argument.

For protected z=(1,2), new x=(3,0), W0=0 and target 1, the minimum-norm preserving edit is (1/3,-1/6). Q24 stores (5592405,-2796203)/S. Its protected output is -1/S rather than zero. Qualification must use actual stored weights and inference.

## 4. From a diagnostic to a circuit proposal

| Condition | Next candidate | Required evidence |
| --- | --- | --- |
| Residuals reachable through B | Protected readout edit | Quantized complete-policy gain and cost |
| Labels conflict at identical observable input | Add an observable distinction or correct the target relation | Distinction available at inference |
| Fixed features lack a useful direction | Add a feature module or specialized Cell | Source lineage, version, matched baseline |
| Reliable separate task context | Freeze old path and route a new Cell | Context errors, shared state, all changed paths |
| New Cell duplicates an existing mapping | Reuse existing Cell | Actual communication, load and retention |
| Protected basis nearly saturated | Specialize or update representation more slowly | Precision, capacity and evaluation budget |

A constructive example isolates routing. Old and new tasks both expose z=1 but demand outputs 0 and 1. No deterministic function of z alone can satisfy both. If observable context c identifies the task correctly, f(z,c)=(1-c)f_old(z)+c f_new(z) preserves the old branch and fits the new one. This construction assumes the context; it does not learn it or demonstrate spontaneous organization. A context mistake selects the wrong mapping, as the earlier retention experiment measured.

Treat encoder, Cells, typed edges, router, state transition and weights as one versioned policy. Frequent intra-task edges should usually stay local; coarse paths can cross devices. Individually useful edits do not establish usefulness of their composition. For two serial scalar Cells with output a*b, parent (a,b)=(1,1) and desired output 2, changing either coefficient alone to 2 reduces squared loss from 1 to 0. Applying both stale proposals gives output 4 and loss 4. Freeze and qualify the joint circuit, or adopt one proposal and requalify the other against that actual successor. Compare the complete candidate with the actual installed parent, including old tasks and rejected-search costs.

## 5. Owners, source dependencies and reproducibility

Use host-constructed data from current Memory Replay and ledger relations. Features, targets and protected examples retain source-use dependencies. Calling data preservation constraints does not remove that requirement. Do not use formal evaluation groups to choose targets or subspaces. A later independent gate evaluates the frozen complete candidate. Publication ACK, head-read permission, selection and authorized final action remain distinct.

Preserving old values does not establish removal of their training-data influence. The current source-list capacity and one-hop adapter's inherited-source limitation remain unchanged.

[check_editability.py](circuit_editability/check_editability.py) uses Fraction arithmetic and rational full-rank factors to construct a projector and pseudoinverse. It verifies feasible/incompatible cases, multiple outputs, nonorthogonal protection, saturation, soft normal equations, preservation and Q24 rounding. It rejects Python -O and creates output without overwriting. These are algebraic diagnostics, not LLM training, timing, native integration or automatic routing evidence.

Run from this directory:

```sh
python3 circuit_editability/check_editability.py --output /tmp/hepta-editability-new-result.json
```

The output path must not already exist. [Frozen exact results](circuit_editability/result.json) and [execution/negative controls](circuit_editability/execution.json) retain the actual checks. Ten matrix fixtures include eight feasible and two incompatible targets. The serial-Cell example is an exact construction, not a measured deployed circuit.
