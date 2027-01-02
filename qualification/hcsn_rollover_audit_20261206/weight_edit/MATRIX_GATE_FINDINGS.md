# Exact preservation is exhausted in the frozen readout

All 54 frozen, stored FP32 training designs have **exact column rank 25**.
Each has 128 rows and 24 normalized features plus an intercept. Two independent
finite-field eliminations, performed on their exact dyadic-rational values,
certify this. Therefore a linear readout update preserving every stored training
key exactly must be zero. This closes the strict-preservation feasibility
question for these frozen heads; it does not rule out approximate retention,
added features, gated new capacity or changes in the hidden dynamics.

The audit consumed only the sealed training features, frozen weights and their
hash manifest. It did not read fresh evaluation results or task labels, choose
a winning model, or change any model. The full numerical record, including
singular spectra and modular pivot-row certificates, is `matrix_gate_results.json`.

## Conditioning is different from exact rank

The following are condition numbers of the **normalized, augmented** designs.
FP32 numerical ranks use relative cutoff `128 * eps32 = 1.52587890625e-5`.
All designs have numerical rank 25 at the FP64 dimension-scaled cutoff and at
the reference solver's relative cutoff 1e-10.

| Arm | Condition-number range across six seeds | FP32 numerical-rank range | Exact rank |
|---|---:|---:|---:|
| HCSN | 396,958 – 1,184,486 | 18 – 21 | 25 |
| Financial force, polynomial features | 196,548 – 408,927 | 18 – 23 | 25 |
| Generic force, financial features | 173,307 – 606,154 | 21 – 24 | 25 |
| Generic force, polynomial features | 127,162 – 721,405 | 20 – 23 | 25 |
| Affine force, financial features | 733,972 – 2,451,652 | 15 – 17 | 25 |
| Affine force, polynomial features | 199,609 – 539,625 | 16 – 23 | 25 |
| Quadratic force, financial features | 697,864 – 2,230,043 | 18 – 19 | 25 |
| Quadratic force, polynomial features | 149,476 – 421,501 | 17 – 22 | 25 |
| Tanh | 43,170 – 299,716 | 22 – 25 | 25 |

The HCSN raw-feature designs have condition numbers about 45.5–61.2 million.
Normalization substantially helps their numerical scaling but does not remove
the weakly represented directions. A loose FP32 cutoff can expose apparent
null directions; calling those directions an exact mathematical nullspace
would be wrong. If they are used for approximate editing, the actual stored
candidate's output changes must be measured.

## Predeclared soft probes

For each head, the protocol requested a +0.01 output change at two synthetic
keys and examined ridge values 0, 1e-6, 1e-3 and 1 without task-based selection.
The local budget was target error <=1e-6, protected training RMSE <=1e-4,
maximum protected change <=5e-4 and a bounded weight-update norm. These are
illustrative local budgets, not task adoption criteria.

At the normalized mean key, all 216 settings failed the protection budget.
Protected training RMSE ranged from about 0.0077 to 0.0101. The unregularized
minimum-disturbance solution sometimes required weight-update norm above 1,900;
regularization controlled that norm but did not make the requested mean shift
compatible with tight old-key preservation.

The second probe lay twice the unit weakest right-singular direction from the
mean. Local budget passes were 7, 10, 9 and 8 of 54 for ridge values 0, 1e-6,
1e-3 and 1, respectively. These are **not capability gains**. The probes lie
about 22,000–1,249,000 training-projection RMS units from the mean in that weak
direction; for the HCSN heads the range is about 200,000–523,000. Reachability
by a real episode was not established. This deliberately exposes how a
near-null direction can support an apparently cheap edit far outside the
training feature support.

Candidate storage and evaluation used FP32 with the same readout operation as
the parent, `features @ weights[:-1] + weights[-1]`. Some tiny ideal updates
still had stored-candidate target errors above 1e-4. The report separately
records error relative to the ideal mathematical target and the actual FP32
increment. A real edit gate must retain this post-cast check; a good FP64
linear-algebra residual is insufficient.

## Verification and implementation boundary

`test_matrix_gate.py` tests the exact-rank certificate on dyadic matrices whose
small singular values are numerically discarded in FP32, and on matrices with
an exact linear dependence. The RLS reference was also hardened: overflow or a
failed linear solve now rejects a proposed update before either the weights or
inverse Gram matrix changes. The new regression test checks preservation of
all RLS state after an overflowing finite input.

For semantic editing, the constant-drift two-risk inverse in the theory package
has its own proven feasible family. The old reservoir's spatially varying
force requires a separate generator-level risk compiler. The strict readout
result above does not prohibit such a hidden-dynamics edit; it means that its
retention cannot be certified by reusing the old frozen-key nullspace claim.
