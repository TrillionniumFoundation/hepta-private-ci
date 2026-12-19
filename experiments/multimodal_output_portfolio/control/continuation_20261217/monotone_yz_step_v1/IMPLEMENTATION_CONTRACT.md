# Monotone Y/Z shadow step — implementation contract

## Frozen scope

- Design: ROOT 2635c25f1c009056914dcfd4336fb6a0f67d157d, with theory-only additions in 96e48ebbffc80084d341d53029f9b4f06f5681c9.
- Fixed read source: 3605d2eb725526f64bc37e239706df2ba449bcfa. The actual lib preimage is 64574bd53bf6c5f181200bdbf692be917de95a98. ROOT must recheck that preimage before applying to a later commit.
- New private module: monotone_yz_step_shadow.rs, 231 lines, e19396886fd0c8b88fa76955a91178dee4822f1a.
- New sibling tests: monotone_yz_step_shadow_tests.rs, 333 lines, 0716ad95b1fc125bdb08a19dfa7695cfabc9b5dc; nine necessary test leaves.
- lib postimage: 6057be18fc410e4b68caa5a53d697c16590ad968. Two unique insertions add one private module and three explicit exports. Total production/test delta +568/-0, with only 231 lines of new arithmetic implementation.
- Existing affine source1504ec, its tests e245bdd, conditional profiles, recursive APIs, owner/default permissions and all scientific sources remain unchanged. No new dependency, build-time data include or caller is added.
- No Rust/Python/candidate/AST/import/H/CI/ref action was performed. Compilation, actual unit outcomes, fix/fmt and postimage behavior remain unobserved; ROOT owns the later ordinary engineering event.

## Domain and reuse

Request is { affine: AffineYzStepRequestShadowV1, gamma_q16: u32 }. All existing units are retained; gamma=gamma_q16/2^16 is in [0,1] with units 1/(utility*second), beta in [0,16]/second. This is a fixed external driver g=r-beta*U-gamma*U*|U|+kappa.Z, not a trained utility offset.

Before clone or normalization, the wrapper checks atoms1..128, dimension1..4, history<=4096 bytes, EVERY innovation vector's exact dimension, original known-left duration1..1,000,000 microseconds, original beta, gamma, and the original measured new-left fee in [0,64]. Pending/Unknown left fees reject. Only then it clones, sets beta=0 and new_left_fee=0, and calls the existing affine evaluator. All original right-fee, zero-probability/zero-tilt row, identity/history, rate, kappa, probability, mean/covariance and nonnegative-tilt checks remain in that actual call.

The wrapper reuses AffineYzStepErrorShadowV1; gamma or original coefficient/fee domain failures are NumericDomain, shape and duration failures retain those variants, unsettled fees are UnknownFee, and checked arithmetic/internal bracket violations are Arithmetic. There is no random macro-duration approximation.

## Arithmetic and interval meaning

The normalized affine receipt gives an outward Q32 interval for C=E[(1+kappa.W)*(v-right_fee)]+dt*r, together with mean_net, Z=E[xi W]/dt and the orthogonal remainder. These latter fields are preserved exactly from that receipt, not recomputed or promoted into a Brownian representation claim.

F(U)=(1+beta*dt)U+gamma*dt*U*|U| has derivative at least1+beta*dt>0. With xi in[-128,64], normalized tilt mass1 and dt*r in[-64,64], C lies in[-192,128]. Its inverse lies in the same range. Subtracting the new-left fee AFTER inversion gives final value in[-256,128]; moving it into the nonlinear driver would change the objective.

For M=10^6,S=2^16,Q=2^32,n=micros,B=beta_q16,G=gamma_q16,x=raw root grid and c=raw C endpoint, compare N=(MS+nB)xQ+nG*x*abs(x) against R=cMSQ. On the search box[-192Q,192Q], |N|<=40128MSQ^2<2^116 and |R|<=192MSQ^2<2^108. Variable multiplications, the polynomial sum and left-fee subtraction are checked i128 operations. No floating square root, transcendental function, clamp or overflow wrapping is used.

Each endpoint search checks its bracket and performs at most41 halvings because384Q<2^41. The lower endpoint uses the largest grid point with F(x/Q)<=C_lower; the upper endpoint adds one raw unit unless exact. The receipt records at most82 bisection iterations, separately from a fixed number of bracket checks.

The result includes the affine C enclosure plus inverse-grid rounding. gamma=0 does NOT universally reproduce the old affine endpoints byte-for-byte. The explicit valid regression dt=1/4,beta=2,p=1/2,W=±1/2,v_raw=1,2 has exact direct-affine U_raw=[1,1], while normalized C_raw=[1,2] followed by inversion returns[0,2]. This is sound containment, not failure or an invitation to narrow the old result.

## Identity and limitations

New profile/input/evidence domain tags bind the normalized affine input and evidence plus original beta, gamma and new-left fee. Duration, rate, kappa, original atom order/law/fees, history and other declarations are already bound by the normalized input. The new evidence additionally binds both returned value intervals and the bisection count. rhs_input_digest/rhs_evidence_digest make the normalized provenance explicit.

All four continuous-model/discretization/critic/owner error bounds remain None; authority is DENY_ALL. A digest or Measured tag does not establish genuine cost, filtration, source-law or owner facts. The function supplies one finite conditional numerical step and no learned/shared-policy optimum or deployment operation.

The two new theory sections in96e48 are consistent when their per-level beta/gamma/duration/M constants are UNIFORM over all relevant states/actions, STOP is an explicit terminal/identity branch, and positive terminal gain is present on every compared complete leaf. Sup-error recursion and a contraction additionally require the stated common law, finite action class and invariant admissible value domain. The old input[-64,64] and possible output[-256,128] do not automatically compose. Shared-z CE-only improvement does not imply improvement for every nonlinear profile.

## Analytic tests

The nine leaves cover signed dyadic roots with left/right timing; one-ulp signed and zero-crossing intervals; the gamma-zero double-enclosure counterexample; extreme C and maximal coefficients; actual joint Z and a two-level exact/interval calculation; three-atom nonzero orthogonal remainder; original beta/gamma/unsettled/out-of-range left-fee rejection; bounded clone inputs plus original covariance/random-duration/zero-mass-right-fee rejection; and identity changes for each normalized-away parameter. Required test names are supplied in the delivery index.

Expected roots and neighbor-grid inequalities were independently checked by bounded BigInt arithmetic on these stated analytic numbers, not by running the Rust code or simulating its bisection. No test execution success or compiler result is prefilled.
