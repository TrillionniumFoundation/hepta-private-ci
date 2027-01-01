# He–Xiong features driving a continuous renewal neuron

This independent research entry point connects the existing finite-maturity
He–Xiong kernel to a continuous two-state renewal system. It includes analytic
state, channel, duration and shared-parameter derivatives. The original
financial maturity and the neural integration duration have separate meanings.

## Source and mathematical scope

The financial dependency is the unchanged R11 kernel at Git blob
509a4811d9f6ac9b96ef8933e82bd8ad6045f040. The implementation checks that identity.
An independent first-passage/boundary oracle is used by the qualification script.

For x = log(V/b), the channels are c = E/(E+b), p = G and h = F.
F is the finite-horizon first-hit probability; G is its discounted first-hit
field. Selecting F as a bounded rate defines this neural model. F is not the
financial process's instantaneous hazard, and G is not a vanilla put value.

The financial domain requires the original kernel's conditions, positive b,
x in [0.0001, 3], and the sufficient stopping inequalities
alpha*b <= P and (r+ell)*alpha*b <= C. An excluded profile is outside this
qualification domain; exclusion does not establish that the original model
is invalid.

The neural state is (boundary_readout, ready), with dynamics

\[
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b_n=\tfrac34\left[(3c+9p)/16+ha/4-b_n\right].
\]

The state b_n is a normalized neural readout, distinct from the financial
default boundary b. The third returned quantity is the integrated expected
event count \(\int h a\,dt\). It can exceed one and is not a probability slot.

For external measurable channels in [0,1], the state box [0,1]^2 is invariant.
The common-input state difference contracts at least as exp(-t/2); the
input-to-state sup-norm gain is at most 2. The proof and the fixed-price
optimal-stopping verification are in the dated research report. Constant
inputs converge to an equilibrium; this unit does not create an autonomous
oscillation.

## Exact frozen-interval map

The interval duration lies in [0,10000] neural units. The implementation
handles duration zero, small durations, equal rates and long finite durations.
It uses stable positive convolution formulas and explicit cancellation
treatments for small-time count and recovery terms.

The returned derivatives cover the two initial states, three channels, neural
duration, nine shared financial parameters and a common shift of all x inputs.
The sequence sensitivity uses fixed initial states and fixed durations.
Arbitrary recurrent feedback into the channel preparation requires its own
Jacobian and stability analysis.

## Reproduce

From the repository root:

~~~sh
OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python tools/hcsn/hx_renewal_20261229/qualify.py \
  --output /tmp/hx-renewal-qualified.json
~~~

The recorded local run tests 41 financial profiles (28 within the declared
domain), 17 points per admitted profile, 30 channel derivative directions,
160 independent augmented-matrix/Frechet cases, a 24-token total sensitivity
and eight invalid-input rejections. The parameter-domain theorem and finite
numerical samples are separate forms of evidence.

The new hx_readout_20261229 entry point consumes actual final state and event
features with the observable-readout API introduced at commit 1301606.
It records synthetic attainable targets, preservation constraints and failed
replay after feature-coordinate or dynamics changes. Neither entry point
establishes multimodal quality or a full-training speed advantage.
