# Joint renewal law VJP: prospective verification v1

Frozen before scientific execution. No training, checkpoint forward, or new
semantic heldout evaluation. Preserve all failures and partial results; never
change the grid or allowances after results.

## Source and scope

Bind joint_renewal_vjp.py blob70239f1ebe24c7452725db5258762f562c2231f0,
proof8dedd3311d6f07e174ebea24080be737068f66b6,
frozen_count_law_vjp.py daafb3d9d6b7479cfb297e0db99cf9862bf66d07,
renewal_risk.py 2af635d167860590a96f7db864511bd57ed78f99,
renewal_reference.py f86da7fdcb20d38844240b1882a36d458a77c72d.
The last dependency supplies count means, never its old Laplace function.
Freeze this protocol/verifier and retain exact source SHA256 before execution.
Physical law is frozen drift/diffusion, instantaneous zero reset, v<b,
b/sigma/t>0, R=rN+qV, eight independent coordinates and eta>=0.
Real-series truncation bounds do not enclose floating-point error.

## High-precision count and joint comparisons

Production tolerance=1e-11, value_tolerance=1e-13, max_terms=100000.
Independent reference: mpmath90, reflection CDF via erfc, p_n for n0..128,
independent omitted moment bounds; exact binary64 input values as reals.
No production gradient or erfcx in this reference.

Count geometry: v={-.2,.2}, mu={-.6,.8}, sigma={.4,.9}, b=.9,t=.8.
Cross reward={-.6,0,.6}, eta={0,1e-12,.7,4}: 96 cells.
Two coordinates (reward,eta), two central-difference steps
h=1e-18*(1+abs(x)),1e-22*(1+abs(x)):384 comparisons.
Identical physical probability tables can be cached.

Joint: v=.15,sigma=.7,b=.9,t=.8,mu={-.6,.9},r={-.25,.35},
q={-.4,0,.4},eta={0,1e-12,.7,3}:48 cells, eight coordinates,
same two steps:768 comparisons. Reference values use the exact Gaussian
measure change and independent direct count probabilities. They are independent
of the VJP implementation, not independent of that primal identity, which was
previously checked against original-drift joint density and is checked below.
At eta0 use the analytic reference extension to small negative eta for central
differences; production still accepts only eta>=0.

For each difference, propagated reference tail/step<1e-40. Two reference steps
agree within1e-28*(1+abs(small-step reference)). Derivative tolerance is reported
real tail+2e-11*(1+abs(reference)); value tolerance is reported gap+
2e-12*(1+abs(reference)). Check count reward derivative>=0, eta derivative<=0
within these allowances. At reward0, reward derivative must equal independently
calculated E[N], not zero. No full-domain numerical certificate is claimed.

## Original-drift joint-density differences

Eight cells: v=.15,sigma=.7,b=.9,t=.8,mu={-.6,.9},r={-.25,.35},
q={-.4,.4},eta=.7. Integrate the original maximum/endpoint law for N=0..32,
voltage[-8,0] and[0,b], fixed Gauss-Legendre orders128/256 per interval.
The integrand uses original drift and rN+qy, no Esscher transform or production
count CE/joint-density function. The killed-kernel difference follows by
integrating the maximum density.
Each of eight coordinates uses h=1e-4*(1+abs(x)),5e-5*(1+abs(x)):
128 derivative comparisons. Evaluate every base/perturbed value at both orders.
Require order difference<=1e-10*(1+abs(value256)), two derivative steps differ
<=2e-7*(1+abs(small-step derivative)), and VJP error<=reported tail+
1e-6*(1+abs(reference)). Retain base probability mass. These are convergence
checks, not certified quadrature or finite-domain error bounds.

## Structural cases independent of finite differences

Conservation: v=.15,sigma=.7,b=1,t=.8,mu={-.6,.9},q={-.5,.5},
eta={0,1e-12,.7,3},r=qb:16 cases. Check Gaussian value, its v/mu/sigma/t/eta
derivatives and J_b+qJ_r=0, J_q+bJ_r=v+mu*t-eta*q*sigma²*t. Do not require
the independent partial J_b=0. Zero payoff: same two mu, q=r=0, four eta:
8 cases. Physical/eta derivatives vanish; J_r=E[N],J_q=E[V] from independent
high precision. Use propagated tails+2e-11*(1+sum absolute terms).

## Resources and evidence

Existing HeptaRuntime ROG CPU venv, one thread, source300s/supervisor330s,
CPUQuota100%,MemoryMax1GiB. No GPU or dependency upgrade. Compile/import and
source-byte preflight are allowed, but no scientific cell runs in preflight.
One unique stable operation identity. New isolated actual_v1 output only.
Save wall/CPU/RSS/runtime versions, reference tables/CDF calls/value calls,
derivative counts, quadrature density calls and production terms. Preserve
analysis.json,summary.json,partial.json,artifact-manifest.json and bound receipt.
complete only after all96/48/8/16/8 sections finish; passed additionally requires
all frozen gates. Input tolerance is an inner target; check each final joint
component against its propagated bound, which may be larger. Failures get
preserved lineage and a distinct version for any subsequent source correction.
This closes only this conditional-law derivative gap, not adaptive Core or
multimodal task quality or global training optimality.
