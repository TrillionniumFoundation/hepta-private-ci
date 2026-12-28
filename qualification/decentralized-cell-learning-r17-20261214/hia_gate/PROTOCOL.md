# R17 HIA two-norm gate — frozen protocol

Date: 2026-12-14. Additive fixed-profile correctness qualification; no timing or generalization claim. No edits to earlier frozen R16/R17 packages.

## Subject

One pure acyclic function: six u64 parameters (m, h, ua_hi, ua_lo, ub_hi, ub_lo) to bool. Limbs encode arbitrary unsigned 128-bit integers ua=2^64*ua_hi+ua_lo and ub=2^64*ub_hi+ub_lo. For 1<=m<=2^28 and 1<=h<=128, return exactly the mathematical-integer predicate 2*h*(ua+ub)<256*m*m; return false outside that domain. This is the strict two-norm sufficient margin gate for lambda=16 and native logits in +/-8*2^24.

The caller binds m to the positive oriented integer logit gap, h to the exact squared query norm, and norms to the same G/T/Q, feature/action order, lambda, D and snapshot. Zero margin, zero query norm, zero-RHS overrides and first-index ties remain a separate caller policy; this kernel refuses m=0 or h=0. It does not authenticate untrusted norms.

## Frozen algorithm

1. Reject unless 1<=m<=2^28 and 1<=h<=128, before unsafe arithmetic.
2. Reject if either norm high limb is nonzero.
3. For m=2^28 use z_minus_1=u64MAX. Otherwise compute ((m*m)<<8)-1 with bounded u64 operands.
4. Compute T=z_minus_1//(2*h).
5. Reject if ua_lo>T.
6. Return ub_lo<=T-ua_lo; subtraction follows step 5.

Use actual control flow, or a proved equivalent operand selection that never evaluates unsafe arithmetic. A select or boolean AND does not itself provide short circuit semantics. No floating point, empirical epsilon, approximate oracle or intentional wrapping arithmetic. HIA's checked left shift checks its count rather than overflow; the independent operand bound must establish that no bits are discarded.

## Independent proof and local oracle

Prove equivalence and absence of arithmetic overflow for all six u64 inputs and arbitrary u128 norms. Compare a checked-u64 simulation with a direct Python mathematical-integer oracle. Input rejection must not rely on Python assertions. Record disagreements as failures.

Predeclared local cases:
- All h=1..128, and m in {1,2,3,15,16,255,256,65535,65536,2^20,2^27,2^28-2,2^28-1,2^28}.
- For each threshold T, all low-limb pairs from {0,1,max(T-1,0),T,min(T+1,u64MAX),2^63-1,2^63,u64MAX}; also splits (0,T), (T,0), (T//2,T-T//2), each with safe +/-1 perturbations.
- Nonzero high limbs {1,2^63,u64MAX}, lows {0,u64MAX}, independently on either side and jointly.
- Invalid m in {0,2^28+1,2^63,u64MAX} and invalid h in {0,129,2^63,u64MAX}, paired with representative valid values and each other.
- 10,000 seeded full-u64/full-u128 inputs and 10,000 seeded admitted-domain threshold-near inputs, seed 17019.
- Existing fixed norm-bridge snapshot: all 256 queries and 6,656 winner/competitor pairs. Hash-check original result, do not refit. Compare to its exact two-norm result and separately count zero, negative or invalid-domain margins.

Freeze Python source before running its oracle. Finite tests supplement the proof and do not establish universal validity.

## Actual HIA path

Read retained language and exact opcode catalog plus compiler, target, lowering and validation contracts before authoring Core. Preserve immutable source and all requests/responses. Use stable request keys; unknown operations are only observed through their original identity, never replaced with a new key. No configuration/permission changes and no adoption.

Attempt one semantic candidate through advertised admission, verification, direct emission, independent native refinement when supported, and finite evaluation. Existing runtime/bootstrap failures are distinct from language capability or predicate failures. Do not bypass a missing runtime or proof requirement.

Freeze Core and native workload before admission/evaluation. Select no more than 128 distinct oracle cases deterministically, covering exact threshold/threshold+1, m cap, h endpoints, nonzero high limbs, invalid domain and seeded cases. Serialize integers exactly per the discovered schema and preserve the expected oracle outputs. Budget: one candidate, <=128 cases, <=120 seconds native wall, <=64 MiB memory, or stricter advertised administrator limits. No speed claim.

## Artifacts and scope

Preserve protocol/source hashes, standalone proof, oracle counts, fixed-input bindings, retained Core, discovery and candidate/verification/emission/evaluation receipts. A receipt establishes only its stated exact subject, profile and assumptions. Finite execution is not a full-language or universal-backend proof.

Success closes a bounded exact decision-primitive implementation gap only. Distributed norm authentication, useful-work utility, learned circuit formation and foundation-model superiority remain outside this experiment.

