# Independent static review: shared matrix endpoint moments

Source: a4459b4f3486a35af1c57f0d6e6c1396a4a5d1c3
Tests: d11a7547230fbbc4379f6d981e6a25f2e16deb4d
Scope: source-level mathematical review only. This reviewer did not execute
the 12 tests or the 6,561 raw-row cases and does not claim their success.

No blocking error was found for the declared input assumption: genuinely
aligned paired real rows in one coordinate system.

1. Let C be the selected independent columns of symmetric S. The code forms
C+=(C^T C)^(-1) C^T and R=C+ S C+^T. Since S=C R C^T, its PSD property is
equivalent to positivity of nonsingular R. The Schur checks are exact. The
pseudoinverse C+^T R^(-1) C+ is correct, and all four Moore-Penrose identities
are checked exactly. Zero-rank shapes and the empty-data identity are valid.

2. F0=B S^dagger and epsilon=e-<F0,B> are the least-squares map and full paired-
row residual. The explicit B annihilates ker(S) check is necessary. Under
the genuine-row assumption epsilon=0 enforces all linear relations in X;
rank(B)=rank(S) then prevents collapse and gives ker(X)=ker(Y).

3. At full rank the exact endpoint map is unique, and positive determinant
is necessary and sufficient for a real time-varying unconstrained L2 control
on any T>0. A single constant real logarithm is not required. With deficient
rank, the independent column bases are completed by coordinate vectors.
Flipping the first unobserved output-basis column reverses orientation without
changing any observed action. The final FS=B and exact residual checks are
consistent with the independently verifiable raw-row endpoint witness.

4. The 2x2 oracle in the tests uses original row determinants and row-space
minors rather than S/B/e or the implementation's RREF. The permutation/tree
tests also inspect the original endpoint action and determinant. These are
meaningful independent tests; their execution remains a separate receipt.

The public SharedMoments constructor and necessary-assumption checks are not
a complete joint row-realizability or authentication gate. For example,
n=rank(S) with excess target energy can pass the preliminary necessary checks
and produce not_reachable although no such paired-row realization exists.
This does not contradict the conditional theorem. Keep the existing genuine-
paired-row premise and false source-authentication/overlap flags explicit;
do not describe this reference as admission for arbitrary untrusted moments.

The witness is an endpoint linear map, not a minimum-energy control trajectory,
historical checkpoint, native-ingress result, or demonstrated training speedup.
