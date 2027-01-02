# Independent pre-execution review: four-cell boundary network

This review reads the new `hx_boundary_network` protocol, fixed roster,
model, independent block oracle and qualifier. It does not import or execute
the model, run a forward pass, compute a reference, or change any frozen HX,
renewal, cost, CE or quality artifact. Numerical passage remains to be
established by the first frozen run.

## Mathematical and implementation conclusion

The reviewed implementation correctly composes four stationary HX
cost-feedback cells into two layers, with three 2-by-2 affine maps and eight
raw gain coordinates: 18+8=26 trainable parameters. The original financial
boundary/cash flow, physical reset, refractory delay, observation and local
threshold window remain fixed. Layers communicate
`expm1(c)/span`, the fixed affine normalization of the physical boundary.

The stationary cost slope is `K_c=-rho Q/gamma`, so
`c_K=-gamma/(rho Q)`. It correctly retains the stationary renewal factor rho;
the different current-only-cost derivative is not substituted here. The
source uses the full frozen HX equity and the same generator's discounted
renewal-count channel, rather than an unrelated two-wall flux.

For the true feedback map,

\[
 G_K=\kappa'(-g_E N-g_N N_K),\quad
 N_K=-\gamma^2N/(\rho^2Q),\quad
 K_z=\kappa'/(1-G_K).
\]

Therefore `m_z=m_K K_z`, `m_gE=m_z U` and `m_gN=-m_z N`. These signs,
the implicit denominator and the stationary cost chain are all implemented
correctly. Directly solving the scalar equation in c is equivalent to
solving the cost fixed point on the strictly monotone declared branch. Its
derivative is `K_c(1-G_K)<0`, and the cost sigmoid places opposite signs at
the two bracket endpoints.

## Uniform bounds and trainable gains

The positive reset and observation gaps hold throughout each window.
The source uses the reviewed lower bound
`Q_min=b0(gamma+1)exp(c_min)`, the minimum rho at c_max, and the maximum
N there. These imply
`M_N=gamma^2 N_max/(rho_min^2 Q_min)` as a uniform upper bound for `|N_K|`.

Softmax of `(0,e,n)` yields the normalized gains with q bounded by
`.4(s_E+s_N)`. The exact-real budget is strictly below .4. Even if a
probability underflows or rounds at floating precision, a numerical budget
of at most .4 leaves at least .6 in the contraction denominator. The actual
solved slopes and residuals still have separate gates; the softmax formula
is not used as a substitute for examining them.

The initial probabilities are (.125,.2,.675), giving q=.35. Both gains are
trainable thereafter. The centering logit initializes each affine bias once;
it is not recomputed during a gain perturbation or after initialization.
Consequently the 26 finite-difference coordinates refer to the same model
that autograd differentiates.

## Actual first-order Torch chain

The custom operation receives three tensors: the batch of controller logits
and two scalar gains. Its saved numerical derivatives are multiplied by the
incoming reverse-mode gradient. Gain contributions are summed over the batch
to scalar shapes. The surrounding Torch softmax remains in the graph, so
the raw-gain cross derivatives are retained. No detach disconnects the
trainable outer gain coordinates; detaching at the custom scalar numerical
forward is paired with its explicit backward by design.

`once_differentiable` explicitly restricts this primitive to first-order
reverse mode, and the qualifier requires a double-backward refusal. There
is no claimed forward AD, vmap, compilation, CUDA, higher derivative or
financial/state-parameter derivative support in this interface.

## Independent comparison design

The fixed full-network comparison is 8 outputs by 34 coordinates (26 model
parameters and 8 inputs), at all three predetermined central-difference
steps: **816 comparisons**. This includes the raw gain chain, affine
parameters, input gradients and cross-sample zeros. Every perturbed forward
re-solves the same feedback equation. No step is selected after viewing
results and no coordinate is discarded for having a small derivative.

The 12 block cases use an independent 80-digit `CostOracle`, original
exact-binary financial inputs, the original full HX resolvent and the
declared negative-side extension. It solves the fixed point independently
and differentiates z/g_E/g_N by high-precision central differences. The
candidate's binary controller endpoints and actual gains are treated as
contract inputs, while the financial function itself is independently
recomputed. High-precision contraction bounds are also saved and checked.
This separates block derivative correctness from merely comparing two
copies of the candidate's implicit formula.

Both negative controls are relevant: omission of `1-G_K` retains the same
forward but changes the derivative; disabling feedback changes the forward
at fixed affine and raw-gain coordinates. Their minimum separation gates
are fixed before execution. Eight explicit unsupported/domain cases must
refuse, including double backward. These controls do not become positive
model evidence if they accidentally succeed.

## Evidence preservation corrections made before the first run

The initial draft journal acquired solved traces only at final postprocessing.
That could lose earlier successful solves and completed finite-difference
columns after a mid-run exception. Before freezing, the author attached
live per-block successful/failed solve lists to the journal immediately
after construction, and retained each finite-difference perturbation's
plus/minus outputs, step and completed column. A completed root that fails
its invariant gate now records its diagnostics before raising. Unexpected
root-solver errors are also retained separately from declared domain refusals.

The final contract also checks the bound constants and initialization values
for finiteness. Fatal artifacts retain their stage and traceback, while
nonfinite diagnostic floats are explicitly serialized. These corrections
do not alter the 26-parameter roster, mathematical derivative, numerical
gates or negative controls.

## Scope of a successful first run

A pass would establish a small, actual, stationary HX boundary-message
network with an explicit first-order BP interface, including learnable
dual-channel gains. It would be a meaningful integration increment beyond
isolated scalar derivatives.

Every observed state is fixed strictly above its moving threshold window.
The network therefore tests the active branch and does not cross the
state kink of the natural event-count risk channel. Financial parameters
and the time-dependent reset/population trajectory are not learned here.
The implementation uses scalar CPU Python/SciPy root solves and reference
pricing; analytic derivatives do not turn these solves into a closed-form
network forward or demonstrate accelerator efficiency. No optimizer update,
dataset-quality result or comparison with Transformer/SNN training time is
part of this qualification.

## Source identity

The successful result now also includes the raw finite-difference progress,
not only the fatal journal. The final field addition was read and verified
without importing the model. **The reviewed source is ready to freeze and
execute once under the fixed protocol.** This is source-review approval,
not a numerical pass.

| Source | SHA-256 |
|---|---|
| PROTOCOL.md | ec2fcd0e1bc5ba312453883511bf2810d7dfa458f66328e15a2cdb5febf9e2e3 |
| cases.json | fb09c71b5d43a240f48129767a61a0984f40221d6ecd1eb14936cc3ae522332b |
| model.py | 18b9488e8a03dea474cc13f10cd42330aad890290e38a1dc83eb701f0d871567 |
| oracle.py | 8166762dfee734b1723d2d1b8d46cb218c9b764e4feb3ea11d4a2918b6c11309 |
| qualify.py | 2e8c5a66b42f417d409c9d1103b7886d69ec528685b227d02097eb0c9ab2df73 |
| requirements_cpu.txt | 5b622aa34e0f690dc79e629ef31bfcfae049043f1901ddcc25e0b5bfb325e879 |
| __init__.py | d56f5c98dec4a5d25cafbcf0dae3b588fc277499cfb8be3c1366e55294343dd9 |

These identities and every reused dependency must be bound by the
experiment's create-only manifest before its first numerical run.
