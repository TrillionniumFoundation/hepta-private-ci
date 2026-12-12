# Positive-kernel normalized regenerative flux operator

This is a construction and numerical qualification following the completed
finite-noise study. Its already observed results are development information.
There is no new data test, model training, neural benchmark, or claim of a new
general approximation theorem. Freeze this protocol and the producer before
building the kernel or evaluating its outputs.

## Fixed process and outputs

Use the unchanged original-price contract and bridge force H, absorbing zero,
reflecting M=1.3, D=.004, reset (.15,.40,.65) with weights (.25,.50,.25), and hard
refractory h=.05. The physical input is I=.48-(D/M)u, so positive dimensionless
u pushes toward the firing wall.

Define bounded active rewards

    g_A(x)=A(x)/(1+A(x)), g_B(x)=L(x)^2/(L(x)^2+.03^2).

These are explicit bounded transforms of the original equity and debt-loss
functions, not the raw financial prices. The original feedback H remains
unchanged. Exact equity is nonnegative. Floating equity in [-1e-10,0) may be
clipped to zero, with original minimum and clip count recorded; any value below
-1e-10 aborts qualification. No other scientific clipping is allowed.

The outputs are z=h/(h+tau), y_A=R_A/(h+tau), y_B=R_B/(h+tau), where tau is the
mixture mean active passage time and R is the mixture expected integrated
active reward. Both rewards are defined to be zero throughout refractory time;
z is the fraction of time spent refractory, and the firing rate is z/h. These
outputs refer to a stationary regenerative process at constant I.

## Positive-kernel construction

For source g=1,g_A,g_B, the backward reward equation is

    D R_g''+(I-H)R_g'=-g, R_g(0)=0, R_g'(M)=0.

Set s=y-x and integrate over x in [0,min(r_k,M-s)]. The denominator kernel has
positive density proportional to exp(-(G(x+s)-G(x))/D), where G'=H. Use one
composite Gauss-Legendre s quadrature split at 0,M-.65,M-.40,M-.15,M, and a
Gauss-Legendre x quadrature for each reset. A scalar DOP853 solve builds G with
rtol=1e-12, atol=1e-13, dense output.

Build exactly two kernels: coarse 32 nodes per s interval and 32 per x interval,
fine 64 nodes per s interval and 64 per x interval. Keep both, with no
post-result node increase or selection. Inner weighted reward averages are
stored alongside each s coefficient, using the same positive weights.

Add one refractory atom with weight h, slope 0, features (1,0,0); every active
atom has features (0,mean_g_A,mean_g_B), slope q=s/M and log weight that includes
the reference .48*s/D. The entire three-channel operator is a softmax-weighted
feature mean with logits log_weight-u*q. Its exact derivative is minus the
feature/q covariance. Since q and every feature lie in [0,1], each derivative
has absolute value at most 1/4. This algebraic bound also holds for the
quadrature representation, regardless of quadrature accuracy.

The module exposes NumPy value/analytic derivative and a Torch forward using
ordinary differentiable tensor operations. Kernel tables are fixed buffers;
the module does not silently make them trainable or call their free adjustment
a physically admissible edit. Gradients through upstream affine inputs still
use the chain rule/BP.

## Frozen numerical comparison

Use all eleven physical I=.40+.02*j for j=0,...,10, plus the previously fixed
I_c from phase_followup, in this order. There is no selected test subset.

An independent reviewer will solve the three backward reward equations and
their input sensitivities using a separate boundary-value implementation,
without importing this kernel module. It must freeze code/plan before reading
new kernel outputs. Shared original-price source identities are allowed and
must be disclosed. Boundary-value solver failures remain failures; do not
increase its tolerance or replace outputs based on agreement.

Predeclared primary numerical gates:

- Fine-kernel three-channel values and u derivatives agree with the independent
  reference within absolute 1e-5, across all twelve inputs and channels.
- Report coarse-versus-fine disagreement, without replacing the reference gate.
- Compare a fixed loss v dot output, v=(.3,-.4,.5), using analytic derivatives
  and Torch autograd in float64: maximum absolute difference <=1e-11.
- Torch float32 versus float64 values and derivatives: <=2e-5 absolute.
- At these twelve inputs and the additional fixed numerical stress inputs
  u=(-1e4,-1000,-100,-10,0,10,100,1000,1e4), all outputs are finite and in
  [0,1] up to 1e-12 in float64; each analytic derivative is <=.25+1e-12.
  Stress cases test representation stability and bounds only, not approximation
  accuracy outside the physical-I comparison grid.

Retain both kernel arrays, all input/output/derivative arrays, warnings, device
and dtype identities, source seals, and timing boundaries. Build time and
forward cost are descriptive CPU measurements only; no GPU speed or training
speed comparison is claimed.

## Scope

Positive-kernel/log-partition identities and classical universal-approximation
results are prior mathematics. This application gives a concrete original-price
regenerative operator with declared dynamics, reset, rewards and gradients.
It does not establish a pathwise event gradient, a dynamically moving free
boundary, arbitrary time-varying input accuracy, three independent latent state
coordinates, multimodal superiority, or replacement of hidden-layer BP.
