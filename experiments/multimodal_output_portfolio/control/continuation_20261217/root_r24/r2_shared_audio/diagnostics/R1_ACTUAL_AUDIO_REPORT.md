# R1 first actual HOLD: audio geometry and a separate constrained-update direction

## Observed outcome and evidence scope

This is exact postprocessing of actual job 1a29e484b69-d253-b232. The complete native qualification is 48ee790d1e4b163057b5389836378051b9356a04, independently reproduced by native_review in peer 7881af0701a5f74946fb332a2a8f168c27b4c360. The original lossless receipt 61f7cba862d2473c80a79a68f4ac817ab3cda6f1 was separately restored here: all ten original files, 3,703,834 bytes, including every candidate F32 word, the original compact and the original audit. The complete decoded compact is 01ca415e1e909d41e4de7d105ad4b3842818e3b3.

Diagnosis source 770c512959f15de8f0e7bffe8bbf96d645b05419, result 14579d5c81bfcd286420d28e3e8e390088d7e54c and complete input map f02cfdbe451b730508854cc52980abdc797de010 perform 636 additional exact checks and 3,235 original compact/mass checks. This is arithmetic on actual observations, not another native model execution, an independent media decode, or new full-media cold qualification.

All three prices have 84/96 quality conditions, zero domain failures, and an inside-ball candidate. The sole rejection is ACTUAL_96_QUALITY. The four failing contexts are P14_03, P15_11, P16_02 and P22_105; each fails its audio condition under all three probability laws. The original accepted tuple remains theta7, beta=0, and baseline00's original cohort/receipt. No result, gate, price or registration is changed.

## Exact audio loss units

The codec has 16,000 audio samples. Exactly 8,000 coordinates lie in the registered damaged support; 8,000 is not the quality denominator's sample count. With signed PCM16 and original quality definition,

    Q_audio = 1 - SSE / D,
    D = 16000 * 65535^2 = 68717379600000.

Fine64 expected differences versus the raw input, with decimals for display only:

| Context | Quality change | Expected SSE change |
|---|---:|---:|
| P06_02 | +1.0422532751282187e-10 | -7162.091394632906 |
| P09_01 | +6.871192930509851e-10 | -47217.03729106819 |
| P14_03 | -2.072743683092898e-10 | +14243.351448459678 |
| P08_25 | +1.9203151456643438e-10 | -13195.9024816246 |
| P15_11 | -1.0287017510938729e-9 | +70689.68872510237 |
| P16_02 | -2.0042714855249086e-9 | +137728.28449227105 |
| P12_05 | +8.413255974005594e-10 | -57813.69044377101 |
| P22_105 | -3.532328390369953e-10 | +24273.23508729091 |

Every sign above is decided by exact integer/rational arithmetic, not subtraction of rounded display decimals. Text, image and video are literal unchanged outputs in all physical leaves. All 48 changed payload instances are audio; there are 298,275 changed-coordinate occurrences across those instances, not that many unique raw coordinates or changed bytes. The warm ledger does not count changed bytes. There are 144 actual numeric head calls, of which 96 positive-beta calls produce integer no-ops. They are not skipped head calls.

## A stronger obstruction: stopping alone cannot repair this actual tree

Freeze the seven actual output leaves for one context. Write their audio SSE changes from the raw root as D0=0,D1,...,D6. The two fair first innovations have child-STOP losses

    A_minus=D1, A_plus=D4,

and continuation-averaged losses

    B_minus=(D2+D3)/2, B_plus=(D5+D6)/2.

Relax the neural policy completely to independent root and child STOP probabilities s0,s_minus,s_plus in [1/16,3/4]. This contains the permitted choices of all three original laws for this fixed tree, even if neural parameter sharing or tied histories reduce the true family. The expected audio SSE change is

    (1-s0)/2 * [
       s_minus*A_minus + (1-s_minus)*B_minus
       + s_plus*A_plus + (1-s_plus)*B_plus ].

Each child expression is affine in its own STOP probability; its exact minimum is one of the two endpoints. Once their average M is known, choose continuation probability 1/4 if M>0 and 15/16 if M<0. This gives the exact minimum in this relaxed fixed-tree stopping family.

For each of the four failing contexts, B_minus>A_minus and B_plus>A_plus, so the minimizing children both take their maximal STOP probability. The resulting minimum expected SSE increases are:

| Context | Exact relaxed minimum SSE increase |
|---|---:|
| P14_03 | 62481/16 = 3905.0625 |
| P15_11 | 669783/32 = 20930.71875 |
| P16_02 | 1345707/32 = 42053.34375 |
| P22_105 | 16343/2 = 8171.5 |

All are strictly positive. Merely improving stopping probabilities, without changing this output tree, cannot satisfy these four raw-audio floors. This is a concrete reason to update the shared generator, rather than let fee-sensitive actor updates dominate.

The bound does not prohibit another allocation tree, another shared-theta point, another residual direction, or a later registered candidate. It is not an infeasibility result for the original global parameter ball. It also does not replace the actual F32 or cold gates.

## What the actual residual directions reveal

For every one of the 48 observed audio parent-to-child changes, let r=parent-target and let delta be the integer PCM displacement. The existing ledger gives ||delta||^2 and the exact qualities give both SSEs. Thus

    SSE_child-SSE_parent = 2<r,delta> + ||delta||^2

recovers <r,delta> exactly without inventing a missing head vector or recomputing a model. All 48 values are in the result. There are 22 positive and 26 negative local inner products. In this observed batch, the sign of each local SSE change agrees with that local inner product.

For the two first-step innovations together, the sums of <r,delta> are:
- P14_03: -15087, with summed squared displacement 52201.
- P15_11: +38001, with summed squared displacement 53875.
- P16_02: +107924, with summed squared displacement 54082.
- P22_105: +2969, with summed squared displacement 51715.

Consequently, interpolating only those first-stage output displacements by a real scalar t gives a first-stage average SSE change
t * sum(<r,delta>) + t^2 * sum(||delta||^2)/2.
For P14_03 the nonincrease interval is 0<=t<=30174/52201. For the other three, that particular pair of output directions worsens the first-stage average for every t>0.

These are conditional output-space segment calculations. They are not a new forward pass, do not show that changing the neural beta follows the same segment, and do not rescale a depth-two path while pretending its parent remains fixed. The terminal displacement's cross term between the two updates is not reconstructed from a norm-only ledger.

## The score gain is a fee gain, while gross media quality decreases

At price 1 under fine64:
- Expected gross joint quality changes by approximately -2.76371673661604e-11.
- Expected fee changes by approximately -0.000783239921488823.
- Rounded mean changes by approximately +0.0007832399012869832.
- NDU changes by an outward-bounded interval around +0.000705365712786125.

The exact scalar identity is delta(unrounded net)=delta(gross)-delta(fee). Text remains the minimum of the four modality qualities at every observed leaf. Therefore delta(gross)=sum_context delta(expected audio quality)/64 exactly. The small remaining difference between rounded mean and unrounded net is preserved and bounded by the original Q32 error; it is not discarded.

Under legacy Hamilton16, the expected fee is unchanged. Its mean change is -1.9895196601282805e-11 and its NDU difference is strictly negative. All three prices and laws are reported in the exact result; none is selected away after observing the outcome.

The reported proxy-gradient block energies explain the update:
- policy blocks account for approximately 0.9999999808429538 of total squared gradient norm;
- audio-head blocks account for approximately 1.2149667496766664e-13.

Complete old/new F32 bytes independently confirm 23,374 changed parameter words. The actual whole change has L2 norm approximately 0.0039062395738725776. Policy-weight and policy-bias norms change by approximately 0.00355176 and 0.00162594, whereas audio-head weight and bias norms change by about 2.71e-12 and 1.36e-9. These exact dyadic parameter-delta sums are saved in the result. They are distinct from the difference in the number of words changed relative to theta0.

Thus the whole-gradient normalization spends essentially all of this proposal on the policy. It does not materially repair the audio residual head. Reported gradients are gradients of the explicitly frozen-history unrounded proxy, not verified derivatives of the integer codec objective.

## Quantization and beta=0 are separate issues

At beta=0 the producer directly reuses raw bytes and does not call numeric heads. Numeric-head dependence of the actual output is exactly zero by construction.

At positive beta, integer rounding creates further flat regions even though heads are genuinely called. For an unsaturated integer anchor and a non-tie point, a sufficient no-op condition is

    |beta * gain * head| < 1/2.

At beta=1/64 this threshold is |head|<1/1024 for PCM (gain 32768), but |head|<64/255 for RGB/video (gain 127.5). The common beta is not a common integer-scale disturbance. The actual 96 no-ops do not mean their smooth proxies have zero gradients. Exact ties and clipping require the original serializer rules and cannot be inferred from this strict sufficient condition.

## Is every quality-feasible NDU direction blocked?

No. There is a simple cost-only direction in the exact-real continuous-law relaxation at the actual beta=0 anchor. Increase only the STOP policy bias while holding other parameters fixed. The ratio of any two non-STOP softmax probabilities remains unchanged, so conditional allocations remain the same in this relaxation. Raw payloads, public histories, hidden transitions, fee amounts and all 96 expected quality values remain fixed. The original parameter point is strictly inside its ball, so sufficiently small real steps stay inside it.

Let h(v)=9v/8+v^3/64 and kappa=1/4. The price-scaled Q32 leaf values obey phi0>phi1>phi2. In a two-outcome node with higher value a and lower value b, a-b in (0,1], the pre-inverse value is

    s*a+(1-s)*b - kappa*s*(1-s)*(a-b)^2,

whose derivative with respect to s is
(a-b)-kappa*(1-2s)*(a-b)^2 > 0.
The derivative of h inverse is positive. Child stopping therefore improves the child value, and root stopping improves the root value because the raw root value exceeds the discounted child value. All context contributions increase.

This establishes a real continuous-law cost-saving direction under unchanged quality. It is not new native F32 evidence, does not assert an infinitesimal direction for quantized Hamilton laws, does not improve media, and does not establish NDU/mean preference separation. It explains why the scientific goal must distinguish generation improvement from fee reduction.

## Isolating the newly revealed public information

At beta=0 the two first innovations produce identical reused payloads, so there are eight child public classes. At the actual positive-beta candidate, audio bytes distinguish the two innovations and there are sixteen classes. This is permitted observable output information; a private innovation is not passed directly into a policy state. It must nevertheless be separated from restoration quality.

The additional exact checker c278c1ba38e1e8c86d0eacca3f3c2c8516a05344, result 81dc12a80e7bdbd8fb534433060a1939ebf14583, map 1b06b0aacb83a75e925eb85cdaf2bbfb87a961b7 holds every actual leaf payoff, fee, modality quality and probability fixed. It evaluates the original two-level NDU once with the actual two child groups per context and once with their mathematical coarsening into one group. All primitive function bodies remain unchanged. Its 39 checks and 5,467 primitive checks include 504 outward inverse computations and 40,320 integer comparisons.

Mean is exactly invariant for all nine price/law combinations. At price 1 under fine64, the refined-minus-coarsened NDU lies in approximately [1.6047510678681875e-20, 1.6049992220519534e-20]. The nine NDU differences are positive but all lie below the original 2^-32 objective margin. Thus this particular information-partition effect is present and numerically tiny compared with the observed roughly 7.05e-4 NDU gain. It is not generated-media improvement; the gross-quality change remains negative.

This fixed-leaf comparison is not a new policy execution or a causal intervention that reruns hidden states and decisions under a different information set. It does not redefine the actual filtration or assert that a coarsened policy can reproduce the current conditional actors. The independently recomputed actual fine-partition intervals match the original complete report exactly. Future R2 candidates still require fresh full public grouping in actual evaluation.

## Separate R2 constrained-update mathematics

Write C_i(theta)>=0 for a differentiable quality margin in a specified branch, g for an objective gradient, and A for the active margin Jacobian. Let M be symmetric positive definite. The linearized feasible cone is K={d:Ad>=0}. Its regularized objective projection is

    min_d 1/2*d^T*M*d - g^T*d, subject to Ad>=0.

The nonnegative dual multipliers solve

    min_lambda>=0 1/2*(g+A^T*lambda)^T*M^-1*(g+A^T*lambda),

and d=M^-1*(g+A^T*lambda). Exact KKT gives
g^T*d=d^T*M*d and lambda^T*A*d=0.
Thus a nonzero projected direction has positive linearized gain; a zero direction is equivalent to g=-A^T*lambda for some lambda>=0.

For affine margins c+A*d>=0 and a trust ellipsoid ||d||_M<=Delta, feasibility is equivalent to

    lambda^T*c + Delta*sqrt(lambda^T*A*M^-1*A^T*lambda) >= 0
    for every lambda>=0.

A requested objective gain g^T*d>=epsilon is added as the row (c_new,A_new)=(-epsilon,g^T). The all-lambda condition is a theorem, not a test passed by finitely many floating iterations. A finite candidate multiplier needs a strict rigorous negative upper bound to establish infeasibility even of this linear model.

The linearized cone is not automatically the true feasible tangent cone. For example C(x)=-x^2 at x=0 has A=0 and a full linearized cone but no nonzero feasible displacement. Strict positive derivatives on all active constraints provide a usual small-step argument under smoothness; zero derivatives require curvature, a constraint qualification, or direct actual verification. Real integer outputs are locally flat on fixed codec cells; crossing a round or history boundary changes the relevant branch. These qualifications are independently reviewed in 0febea0d8e2ce2216f8defb3706014eb4a0a3fef.

R2 must therefore use this projection to generate finite proposals, with the original exact actual gates as the acceptance rule. A separate restoration-feasibility step can restrict the shared update to the damaged-support audio-head rows, normalize constraint rows in native PCM SSE units, and keep policy parameters fixed so the fee gradient cannot consume the update. The parameters remain one common head used by every context and both innovations; independent per-example output variables are not introduced. Unselected parameters and the global ball stay fixed. Actual whole-tree evaluation must still recompute feedback, probabilities, public aliases and all modality conditions. Whether this restricted shared subspace contains a useful candidate is an experiment, not a conclusion of the dual formula.

A bounded R2 proposal/driver is now source-complete as original R1 core plus an independent extension: core abb487def11865ce85d0bab604ab6531e1163ffd and zero-argv caller ce7992290f53bfea2b3d0e01306784b68de2a9ed. Native execution and its operational packet remain pending. It is a separate study, never a replacement for the frozen R1 attempts. The already prepared next R1 request is e337b575c387f42eb8c884c85d6d696104fd8502 and retains the original accepted tuple.
