# HX boundary network: pre-execution protocol v1

This new directory implements a CPU float64, first-order PyTorch BP interface
for the reviewed stationary cost-feedback model. It does not modify any frozen
HX, local-cost, renewal, CE, physical-tangent or task-quality source/result.
No remote qualification, large model, training dataset or performance claim is
part of this protocol.

## Model and exact trainable coordinates

Four HX cells form two layers of two cells. Three 2-to-2 affine maps are
trainable: before layer 1, between the two boundary layers, and the output
readout. They contribute 18 parameters. Each cell has two additional trainable
raw-gain coordinates, contributing 8, for exactly **26 parameters**.

Financial parameters, original b0/cash f_b0, drift/volatility, physical reset,
delay, observation x and local threshold window remain frozen. All
observations have x>c_max with a fixed positive distance.

For each cell, define K_l=K(c_max), K_h=K(c_min), Delta=K_h-K_l and
kappa(v)=K_l+Delta*sigmoid(v). The true feedback is

K = kappa(z + g_E U(K,x) - g_N N(K,x)).

It is solved directly in c by
K(c)-kappa(z+g_E U_c(x)-g_N N_c(x))=0. A nested cost inverse is not used at
every feedback evaluation. Layers transmit the normalized physical boundary
message m=expm1(c)/span=(b_neural/b0-1)/span, not a 0/1 event.

The frozen mathematical source is `hcsn_cost_feedback_and_direct_edit.md`.
Every input sample defines a stationary control problem; batches are not
interpreted as time samples from a nonstationary population.

## Contraction and trainable gain budget

The local cost family has Q=E_ext''+gamma E_ext' and rho=1-s exp(-gamma(a-c)).
Use the analytical bounds

Q_min=b0*(gamma+1)*exp(c_min),
rho_min=1-s*exp(-gamma*(a-c_max)),
N_max=exp(-gamma*(x-c_max))/rho_min,
M_N=gamma^2*N_max/(rho_min^2*Q_min), kappa_Lip=Delta/4.

For raw gains (e,n), set (s0,sE,sN)=softmax(0,e,n) in Torch, and
g_E=.4*sE/(kappa_Lip*N_max),
g_N=.4*sN/(kappa_Lip*M_N).
Thus the sufficient contraction bound is
q=.4*(sE+sN)<.4 in real arithmetic. Floating saturation at <=.4 still leaves
a strictly positive .6 contraction margin. Both gains start strictly positive.

Initial raw gains are (log(1.6),log(5.4)) for all four cells, giving initial
weights (.125,.2,.675) and q=.35. They are trainable after initialization.
The complete outer softmax chain, including its cross terms, must remain in
Torch's graph. No detach of raw gains or adaptive recentering is permitted.

The scalar custom primitive accepts (z,g_E,g_N). With
G_K=kappa'*(-g_E*N-g_N*N_K),
K_z=kappa'/(1-G_K),
K_gE=K_z*U, K_gN=-K_z*N,
and m_K=exp(c)/span*(-gamma/(rho*Q)), its first derivatives are
m_z=m_K*K_z, m_gE=m_z*U and m_gN=-m_z*N.
The gain tensors are scalar and shared across a batch; backward must sum
their batch contributions to scalar shapes.

## Torch contract and dependencies

The custom operation accepts only finite CPU torch.float64 tensors; all
financial/state constants are Python/reference constants. It provides only
first-order reverse-mode autograd. Backward uses once_differentiable; double
backward must fail explicitly. CUDA, forward-mode/vmap/compile support,
higher derivatives and physical/financial parameter gradients are not claimed.

The baseline environment lacked Torch. A separate scratch dependency directory
was populated from the official CPU wheel index. The observed package is
torch 2.15.0+cpu with torch.version.cuda=None. Dependency installation and import
checks are not model qualifications; the actual model has not run before this
protocol/source review. Record precise runtime package versions in the result.

Official API reference:
https://docs.pytorch.org/docs/2.15/notes/extending.html
The implementation follows the documented custom Function/backward pattern
and explicitly restricts double backward. The registered multi-step full
Jacobian comparison below is the actual gradient check.

## Fixed roster and initialization

`cases.json` fixes four cells:
short financial (.2,.01), baseline (1,.01), another baseline reset/delay,
and long financial (10,0). Their threshold windows are +/- .6*span, strictly
inside the previously declared local branch. The source span is retained as
the physical-message normalization.

The 18 affine initial weights and bias offsets are fixed in cases.json.
For each cell compute its initial-gain centering logit once:

z0=logit((K0-K_l)/Delta)-g_E*U_0(x)+g_N*N_0(x).

Layer 1/2 trainable biases are initialized to z0 plus their declared offsets.
This is initialization only. Biases and raw gains are independent trainable
coordinates thereafter; z0 is never recalculated after a gain perturbation.
The readout bias is the fixed declared initial vector.

Inputs are one fixed 4x2 batch. Outputs are 4x2, eight scalar outputs.
Check the entire output Jacobian with respect to every one of the 26 model
parameters and every one of the eight input coordinates, including cross-sample
zeros: 8*(26+8)=272 derivatives. Use all three predeclared central-difference
base steps [3e-4,1e-4,3e-5], scaled by max(1,abs(coordinate)), yielding
**816 full-network comparisons**. No step or coordinate is dropped based on
results. Each finite-difference forward re-solves the feedback fixed point.

Independent 80-digit block oracle: four cells times z in {z0-.5,z0,z0+.5},
12 cases. It uses the original exact-binary full HX closed-resolvent oracle,
the explicit negative extension, high-precision c-root solving and
high-precision central differences with factor 1e-18 for z/g_E/g_N.
Window endpoints and gains used by the block are retained as exact binary64
contract inputs in that oracle. Independently recalculate the contraction
bounds from high-precision financial parameters as an additional audit.

## Numerical gates

Normalized error is abs(actual-ref)/(1+abs(ref)). Every nonzero reference
also retains its relative error, even when below the extra relative gate floor.

| Check | Gate |
|---|---|
| Full network Jacobian, every coordinate and all 3 steps | normalized <=2e-6; relative <=2e-4 when abs(ref)>=1e-6 |
| Block oracle c | absolute <=1e-10 |
| Block K/U/N/message | normalized <=3e-8; relative <=3e-6 when abs(ref)>=1e-7 |
| Block z/g_E/g_N derivatives | normalized <=2e-8; relative <=2e-6 when abs(ref)>=1e-8 |
| Feedback equation residual | normalized <=1e-10 |
| Gain contraction budget | q<=.4+1e-12 |
| Actual feedback derivative | abs(G_K)<=q+1e-10 |
| Implicit denominator | 1-G_K>=1-q-1e-10 |
| Root and active margin domain | c strictly inside declared window; x-c>=x-c_max>0 |
| Floating sigmoid numerical domain | feedback argument abs<=30; otherwise refuse |

All newly solved block traces, including finite-difference calls, retain their
residual/domain/gain diagnostics. Repeated exact argument tuples may be cached,
but cache hits cannot change the mathematical map or backward formula.

## Negative controls

1. Keep the solved forward unchanged but omit 1-G_K in backward.
   Require maximum normalized full-network Jacobian discrepancy versus the
   registered middle-step FD reference >1e-4. Also require at least one
   independent block derivative relative discrepancy >1e-3.
2. Disable both feedback terms in the forward, keeping the same affine
   parameters, raw gains and initial biases. Require at least one normalized
   output discrepancy from the real-feedback network >1e-4.

Both controls are deliberately incorrect variants and are recorded separately.
No successful negative-control error is counted as a valid model derivative.

## Refusals and evidence

Require explicit refusal for float32, non-CPU (meta) tensor input, nonfinite
input, negative gains, over-budget gains, observation not strictly above the
window, a saturated numerical sigmoid argument, and double backward. These
tests do not probe a remote GPU. Invalid inputs are not silently cast/clipped.

Bind protocol, roster, new source, theorem inputs and every reused dependency
through a relative-path SOURCE_MANIFEST before the first numerical run. Verify
identity before importing the model. The first result is create-only
result_v1.json, including all comparisons, failed rows, exceptions, negative
controls, source/version identity and wall time. A fatal-failure journal and
safe NaN/Inf serialization must preserve setup failures as well.

The fatal journal attaches each block's live solve traces immediately after
construction, not only at the final summary. It retains each completed
finite-difference column (plus/minus/step/derivative), and the current partial
perturbation, so a later failed column cannot erase earlier work. Root-solver
failures and completed roots that fail invariants are recorded before raising,
separately from the declared invalid-input refusals.

A successful run establishes a small stationary HX boundary network with an
actual first-order BP interface. It does not establish dataset accuracy,
full-physical learning, a nonstationary population trajectory, end-to-end
multimodal training, or an advantage over Transformer/SNN training time.

