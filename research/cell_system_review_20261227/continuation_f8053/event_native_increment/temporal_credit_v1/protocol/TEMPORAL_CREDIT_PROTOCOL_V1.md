# Last-layer drive/time continuous temporal credit — preregistered v1

This is a separate stage after the retained complete-forward v2. Its protocol
is fixed before native credit compilation or measurement. The stable v2 hot
path and its results are not modified.

## Object and complete parameter scope

Trainable coordinates are every 64x64 weight and 64 biases of the last layer's
drive and time matrices: 8,320 coordinates. The input projection, first layer,
last-layer gate/out matrices and seven readouts remain fixed. Parameters stay
constant throughout each whole episode. Loss is sum((head-target)^2)/(2*T),
summed over all 28 heads and 1–16 events; targets lie in [-1,1].

Differentiate the continuous real-valued HCSN model, not integer truncation.
Its exact flow preserves the state square, so state projection is redundant
in the real model. Q40 arithmetic approximates continuous derivatives.
Last-layer input and gate depend only on the frozen first layer; there is no
missing trainable dependence through that normalization or gate.

Each parameter carries b and ready eligibility: 16,640 scalars. Fixed initial
conditions use zero. Caller-supplied initial eligibility is a declared initial
tangent and must lie in [-4096,4096]. Loaded continuation is admitted by the
host only with matching full parameter identity and primal checkpoint; changing
weights invalidates old eligibility. The native byte kernel assumes that
identity binding, just as its byte ABI assumes live and exclusive allocations.
A reset clears the corresponding primal state to defaults and eligibility to
zero. Current-interval gradient accumulation starts at zero.

For split calls, combine per-segment mean gradients by T_segment/T_total,
not by adding segment means. Parameter identity stays fixed across all segments.

## Continuous derivatives

Let c=.825-drive, y=max(c,0), z=exp(-y). On c>=0,
call_y = A*(3z-3z^3)+U*(4z-4z^4)+W*((1-4y)*z^4-z).
call_drive is its negative, and is zero on c<0.
put_drive=9*y*exp(-3y) on c>=0 and zero otherwise.
hit_drive=(.75+y)*exp(-2y) on c>=0, otherwise .75*exp(2c).
One-sided limits agree at c=0.
dt_time=.95*sigmoid(time)*(1-sigmoid(time)).

For each kind k in {drive,time}, let d denote its scalar differential:
lambda=.5+hit, eq=.5/lambda, deq=-(eq/lambda)*dhit;
steady=(3call+9put+4eq*hit)/16 with its ordinary product derivative;
ddb=-.75*db*ddt; dda=-da*(dt*dlambda+lambda*ddt);
gap=(lambda-.75)*dt; dgap=dt*dlambda+(lambda-.75)*ddt;
I=dt*db*phi(gap);
dI=(db*ddt+dt*ddb)*phi+dt*db*phi_prime*dgap;
g=.1875*hit*I; dg=.1875*(dhit*I+hit*dI);
drb=-ddb*steady+(1-db)*dsteady-dg*eq-g*deq;
dra=-dda*eq+(1-da)*deq.

At fixed prestate:
local_b_partial=ddb*b_previous+dg*ready_previous+drb;
local_ready_partial=dda*ready_previous+dra.

phi_prime(g)=sum((-1)^(j+1)*(j+1)*g^j/(j+2)!, j>=0).
Native arithmetic uses terms j=0..15, rational coefficients rounded to Q40.
This approximates the analytic derivative, not the derivative of Q40 rounding.

For v=[normalized_input,1], every row/feature eligibility updates as
E_b_next=db*E_b+g*E_ready+local_b_partial*v,
E_ready_next=da*E_ready+local_ready_partial*v.
The full readout adjoint is
U=W_heads^T*(heads-target),
A_b=6*residual_scale*gate*(W_out^T*U).
Accumulate A_b[row]*E_b_next for every coordinate, then divide by T.

## Native layout and bounded arithmetic

The credit entry runs the complete qualified v2 forward first, then continuous
partials, eligibility and full matrix readout adjoint inside the same HIA
artifact. It accepts no host-computed primal tape. Request version is 3;
the forward parameter/state/event layout is followed by 16,640 initial
eligibilities and T*28 targets. Output includes the complete registered forward
trace/state, 8,320 mean gradients, 16,640 final eligibilities and mean loss.

Native admission guards require absolute local state partials <=32, b adjoint
<=16, head error <=64, and updated eligibility <=4096. Refusals leave caller
output unchanged. These are explicit restrictions of this credit profile, not
a theorem that every possible continuous trajectory meets them.
For 16 events gradient accumulators are bounded by
16*16*4096*Q=2^60. Check every split-multiply intermediate with its actual
per-operation bounds; the forward-only blanket operand bound 64 does not
cover eligibility. Include all trace, gradient, tangent and adjoint buffers,
and the complete readout adjoint, in resource and cost accounting.

## Independent acceptance

Require bit-for-bit equality against an independent big-integer evaluator for
all gradients, final eligibilities, loss and forward traces. Also use a separate
continuous F64 analytic evaluator and central finite differences of the full
continuous objective. Perturbed parameters stay F64, without recasting to F32.

Freeze finite-difference steps 1e-3, 3e-4 and 1e-4; cover at least 64 selected
matrix/bias coordinates and 16 normalized full-parameter directions. Include
both families, multiple rows, biases, resets, temporal carry, one-step and
multi-step episodes, and same-parameter split-call continuation. Reject host
continuation identity mismatches before native dispatch.

Native-vs-continuous and continuous-vs-finite-difference acceptance is absolute
error <=2e-6 + 2e-4*abs(reference). These are preregistered engineering targets,
not a global gradient error theorem. Record all coordinates/directions, step
sizes, absolute/relative errors, failed attempts, digests and full CPU/wall
costs. The stage returns gradients; it does not update model parameters or
claim learned task generalization.
