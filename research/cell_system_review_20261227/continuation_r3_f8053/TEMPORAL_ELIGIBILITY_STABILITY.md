# Continuous temporal eligibility: uniform stability

This independent analysis concerns TEMPORAL_CREDIT_PROTOCOL_V1.md,
SHA256 8f6454f97ffc1d7d54a0dd17cb08324b90a3086846a28a9876f2a632a04f4b6b.
Native gradient qualification is separate execution evidence.

The input sequence and targets are fixed for differentiation. The first
layer, input projection, last-layer gate/output and readouts are frozen.
The 8,320 drive/time parameters remain fixed throughout an episode and
its continuations. The normalized last-layer input is consequently
independent of these parameters. No derivative through an external
environment is included.

## Local sensitivity

The original exact affine update is the flow over delta in [1/20,1] of
\[
\dot r=\tfrac12-(\tfrac12+h)r,\qquad
\dot b=-\tfrac34b+(9c+27p)/64+(3/16)hr.
\]
This follows by cancelling beta*s-eta*h*e=(9c+27p)/64 in the original
equilibrium formula. The invariant square [0,1]^2 and state-Jacobian
bound rho=40/41 are proved in
[EVENT_STEM_NUMERICAL_REVIEW.md](EVENT_STEM_NUMERICAL_REVIEW.md).

Let subscript d denote drive differentiation at fixed incoming state.
The channels satisfy |c_d|<=Lc=1932661/1202364, |p_d|<=3/e<3/2,
and 0<=h_d<=3/4. Variation of constants gives
\[
r_d(t)=-h_d\int_0^t e^{-\lambda(t-u)}r(u)\,du,\qquad |r_d(t)|\le3t/4,
\]
\[
b_d(t)=\int_0^t e^{-3(t-u)/4}
[(9c_d+27p_d)/64+(3/16)h_dr(u)+(3/16)hr_d(u)]\,du.
\]
Since 0<=t,h,r<=1,
\[
|b_d(t)|\le[9Lc+27(3/2)]/64+9/32
=9748027/8550144<6/5.
\]
Thus the local drive sensitivity in infinity norm is below 6/5.

For time, delta_time=(19/20)*sigmoid*(1-sigmoid)<=19/80.
Within the invariant square, |r_dot|<=1 and |b_dot|<=3/4:
the b forcing is between zero and (9+27+12)/64=3/4.
Differentiating the flow duration gives
\[
|r_{\rm time}|\le19/80,\qquad |b_{\rm time}|\le57/320.
\]
The local time sensitivity in infinity norm is therefore at most 19/80.

## Uniform eligibility bounds

For one parameter, let v be its normalized input coordinate or the bias
feature one. Positive-epsilon RMS gives |v|<=8. Its two-state tangent obeys
\[
E_{t+1}=A_tE_t+\ell_tv_t,\qquad \|A_t\|_\infty\le\rho=40/41.
\]
Set K_drive=48/5 and K_time=19/10. Then
\[
\|E_n\|_\infty\le\rho^n\|E_0\|_\infty+
K(1-\rho^n)/(1-\rho).
\]
Zero initial tangents have bounds independent of episode length:
\[
\sup_n\|E_n^{drive}\|_\infty\le1968/5=393.6,\qquad
\sup_n\|E_n^{time}\|_\infty\le779/10=77.9.
\]
For a loaded tangent the bound is max(||E_0||_infinity,K/(1-rho));
reset restarts it at zero. The continuous [-4096,4096] tangent box is
therefore invariant. This theorem alone does not prove Q40 tangents
stay inside that box; native code retains its explicit admission guard.

Loaded eligibility is a derivative only if bound to the same complete
parameters, input history and primal checkpoint. Changing weights invalidates
old eligibility even if its numerical values remain bounded.

If the complete readout adjoint is bounded by 16, each continuous mean
gradient is bounded by 16 times its corresponding tangent bound. A
T-event gradient sum is divided by T. Split-call mean gradients must
be combined with weights T_segment/T_total.

## Phi-prime arithmetic

The native derivative polynomial is
\[
-\sum_{j=0}^{15}(j+1)(-v)^j/(j+2)!,\quad v\in[-1/4,3/4].
\]
Its tail is at most (4/3)*(3/4)^16*17/18!, using the alternating
remainder for positive v and exp(1/4)<4/3 for negative v.
Coefficient rounding and Horner truncation add at most 6q.
The checked total is 6.000039014556871q<16q, where q=2^-40.
Together with |phi'(v)|<2/3, the native polynomial's absolute value
remains below 3/4.

## Reproduction and meaning

Run [verify_temporal_eligibility_bounds_r3.py](verify_temporal_eligibility_bounds_r3.py)
with Python 3; its actual output is
[TEMPORAL_ELIGIBILITY_BOUND_RESULT.json](TEMPORAL_ELIGIBILITY_BOUND_RESULT.json).
The checker uses exact rational constants, no model evaluations and no
empirical tolerance changes. The ODE proof above supplies its mathematical
structure.

This result supports persistent credit for the declared fixed-parameter
last-layer model. Full-network differentiation, accepted weight updates,
independent future-task gains and evolution of the improver require
their own implementations and evidence.
