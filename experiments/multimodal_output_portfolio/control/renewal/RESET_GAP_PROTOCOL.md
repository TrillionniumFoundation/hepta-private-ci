# Prospective protocol: fixed-gap reset-law training interface v2

Purpose: validate the joint-law score/sampler interface for nonlinear downstream
rewards. This is numerical kernel verification, not model training or semantic
quality. Freeze implementation, proof, runner and dependency Git blob identities
before execution. Retain failures, warnings, partial outputs and source lineage.

## Dependencies

Production: reset_gap_law.py. Previously frozen independent analytic oracles:
joint_renewal_vjp.py, Git 70239f1ebe24c7452725db5258762f562c2231f0;
frozen_count_law_vjp.py, daafb3d9d6b7479cfb297e0db99cf9862bf66d07;
renewal_risk.py, 2af635d167860590a96f7db864511bd57ed78f99;
renewal_reference.py, f86da7fdcb20d38844240b1882a36d458a77c72d.
The old Laplace function is not used. Bind every actual source byte before
importing project modules; record both Git blob identity and SHA256 at execution.
Do not rerun the previous eight-coordinate experiment.

## Deterministic checks

1. Point checks: geometries (v,mu,sigma,b,t):
   (-.2,-.6,.7,.9,.8), (.15,0,.7,.9,.8), (.2,.9,.7,.9,.8),
   (.899,-.6,.3,.9,.05); counts 0,1,3; gaps b times
   1e-10,.3,.9,1.1,3. Thus 60 points. Independently evaluate the original
   reflected terminal-voltage density at 90 digits, substituting y=b-u while
   fixing u. Five symmetric derivatives at steps 1e-18,1e-22 give 600 checks.
   Allow log-density error 5e-11*(1+abs(reference)); score error
   5e-10*(1+abs(reference)); MP step disagreement 1e-24*(1+abs(reference)).
2. Boundary geometry (.15,.2,.7,.9,.8), n=0, gaps 10^-2 through 10^-10.
   Final density/(C*u) and u*fixed-voltage barrier score are within 1e-7 of 1;
   final gap-score limit within 1e-6*(1+abs(limit)).
   Integrate both score second-moment densities on annuli
   [10^-k,10^(-k+1)], k=2,...,9 with 64 Gauss points. The last naive annulus
   integral/(C*log(10)) is within 1e-6 of 1; the last gap integral is below
   .02 times its predecessor. The divergence theorem comes from the proof,
   not these finite annuli.
3. Linear payoff quadrature: v in (-.2,.2),mu in (-.6,.9),sigma=.7,b=.9,t=.8,
   r in (-.25,.35),q in (-.4,.4),eta in (0,.7,3): 48 cells.
   Counts 0,...,24; gap intervals (0,b),(b,b+8); 128 and 256 Gauss points
   per interval. Recover all eight gradients using the new score and direct
   payoff/risk terms. Compare to the frozen joint VJP; final value/gradient
   error and inter-grid changes <=2e-8*(1+abs(reference)).
4. Nonlinear utility:
   R=.55*exp(-(V-.2)^2)+.45*exp(-.1*(N-1)^2-.3*(V+.1)^2).
   v=.15,mu in (-.6,.9),sigma=.7,b=.9,t=.8,eta in (0,.7,3): six cells.
   Five physical gradients, FD steps 1e-4,5e-5. Independent reference
   integrates original-voltage density on (-8,0),(0,b), 256 points per
   interval and counts 0,...,24. Error allowance 2e-6*(1+abs(reference));
   128/256 gap-grid convergence allowance 2e-8*(1+abs(reference)).
   This bounded analytic utility is not a trained multimodal decoder.

Quadrature checks are finite-domain convergence evidence, not rigorous
quadrature or F64 enclosures. Preserve mass, score means and every difference.

## Exact-law sampling diagnostics

Use the first three point geometries, 65,536 IID draws per geometry, seeds
902501,902502,902503 respectively. Save count, gap, voltage, endpoint, maximum
and all five scores in three NPZ files. Check count categories 0,...,7 and >=8
against first-passage probabilities with allowance
6*sqrt(p*(1-p)/N)+2/N.
Score means must lie within six empirical SE plus 1e-4 of zero.
For r=.35,q=.4,eta in (0,.7,3), compare all five physical gradients with the
frozen joint VJP within six IID delta-method SE plus 3e-4. Retain all nine
ratio estimates and effective sample sizes. These statistical checks do not
establish finite-sample unbiasedness at positive risk or prove finite variance.

## Contracts and resources

Reject invalid physical domains, noninteger/negative/out-of-range counts,
nonpositive gaps/base exponentials, and the n>0,u=b derivative kink.
For reward [.1,.3,.8], verify reported CE at eta=1e-12 differs from its
risk-neutral mean by <=1e-10, with zero score and payoff gradients.
No training, weights, GPU, neural forward, or HIA execution is involved.

HeptaRuntime Colab/Kaggle remains the preferred training route. At preparation,
H authoritative reads time out and the local execution environment is offline;
no remote unknown job may be duplicated. This short pure-reference check may
run in a targeted GitHub Actions job with contents:read permissions and a
10-minute job limit, or on a recovered bounded CPU host. Freeze the selected
route in its receipt. Use one numeric-library thread, a 180-second scientific
limit and an independent outer timeout. Record whether a real memory limit
exists; aim below 512 MiB RSS and 30 MiB outputs without falsely claiming
enforcement. Record platform, package versions, wall/CPU/RSS and artifacts.
No successful scientific execution is claimed by this protocol.

## Pre-observation static-review revision v2

The first draft was never scientifically executed. Independent review found
that radical-delta can overflow although the negative-branch maximum offset
is representable. Root review also found that an unrequested divergent
1/u diagnostic could unnecessarily reject a finite fixed-gap score.
Use the scaled bridge root and half-sum; compute moving-support diagnostics
only when explicitly requested. Add three fixed range checks: gap=1e-310
must return finite fixed-gap scores at (.15,.2,.7,.9,.8); base Z=0,E=1 at
(v,mu,sigma,b,t)=(0,-1e308,1,1.1e-309,1) must give N=4 and maximum/(5e-309)
within 1e-12 of one; at (0,1.2e308,1,1.6e308,1), N=0 and maximum/(1.2e308)
within 1e-15 of one. These are pre-execution range fixtures, not added media
trials. All original scientific grids, seeds and allowances are unchanged.
The proof names the voltage density rho_0 to avoid confusing it with gap p_0.
The lineage receipt retains the earlier source/proof/protocol/runner identities.
