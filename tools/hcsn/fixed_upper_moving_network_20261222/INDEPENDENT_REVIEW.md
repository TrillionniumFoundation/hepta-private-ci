# Independent review of the direct-target moving network

## Source snapshot and review scope

The reviewer read direct_target.py, network.py, qualify.py and the entire
saved qualification report. No source was modified and no qualification
or real-data fitting was rerun.

| File | SHA256 |
|---|---|
| direct_target.py | f178be87b3bda495a0bf8ec49419a99057f90748c4c7cc0d2873be9b69618cca |
| network.py | b523e358dbf9ce3279165dbb2748787745c2ad80c8cc01d5cfd438d6c41ac391 |
| qualify.py | 12f1c459a5166d50e2f3a9a63a90bad2b00856d74409ad1ff1046ab5bcaddfa9 |
| QUALIFICATION.json | f89be1c06f21863e9a655c10315c3c209d67f3f52ca52c8fdaf132733aa7eb1a |

The report agrees with these identities and with its frozen scalar,
geometry and moving-phase dependencies.

## 1. Direct boundary parameterization and scalar reverse

DirectTargetPhase preserves the original actual-boundary channel family,
exact b clock, RK4 stages and stage reverse. Its second held control is
the target boundary itself. Therefore the final target cotangent is
returned directly, without multiplying by beta'(K).

K_H(target) and its slope are metadata for interpretation/oracle checks;
they do not define a hidden held-cost control. No cost inverse is called
by step or pullback. Fixed-box construction still performs its endpoint
inversions, which the qualification records separately.

For the same target, direct and cost modes use the same stage boundaries
and x/v map. Their derivatives obey

\[
 \bar K=\bar b_{\rm target}\beta'(K),\qquad
 \bar b_{\rm target}=\bar K K_H'(\beta(K)).
\]

The code and three oracle cases implement these identities at the
target, without confusing them with the channel shape derivative at
the current actual b.

Boundary-sigmoid and cost-sigmoid controllers are distinct parameter
families. The qualified implementation correctly states that distinction.

## 2. Shared clock and complete reverse

For layer l, the macro-step input message is the external input at l=0,
or the old lower-layer margin/Risk values at l>0. All controls are
formed before any cell advances:

\[
 u_l=U_lm_l+\text{bias}_l,\qquad
 \widehat b_l=b_-+(b_+-b_-)\sigma(V_lm_l+\text{offset}_l).
\]

The layout is cell-major (margin,Risk). The saved observation-Jacobian
rows [2,1] have exactly that order, including the margin's +1/−1
dependence on physical x and actual b.

Given each cell's control cotangent, the implementation forms

\[
 \bar z_l=(b_+-b_-)\sigma(z_l)(1-\sigma(z_l))
               \bar{\widehat b}_l,
 \qquad
 \bar m_l=U_l^\top\bar u_l+V_l^\top\bar z_l.
\]

The U/V outer products and bias/offset sums are correct.
For l>0, the message cotangent is multiplied by the OLD lower state's
margin/Risk Jacobian and accumulated into before_bar. It is not passed
through the lower cell's current step as an after_bar. The native cell
old-state cotangent is added to the same before_bar accumulator.

Time reversal then carries all layer old-state cotangents into the
preceding macro step, correctly restoring the across-time influence.
Streaming composition retains this full state, not just the two
transmitted coordinates.

Accordingly a first-step top-only objective has zero lower-layer
parameter/external-input derivative when initial states are fixed.
It can depend immediately on the old lower state and can depend on
lower parameters across subsequent steps. This is a causal macro-step
delay, not a missing derivative.

## 3. Trace and interface identity

Parameters and arrays are copied into immutable byte-backed snapshots.
The configuration signature includes physical, temporal, geometric and
linear-bound settings. Parameter signatures include shapes and bytes.
Step and sequence reverses check those identities, including consistency
of every saved step with the sequence's parameter snapshot.

The saved qualification tests 332 immutable trace arrays, rejects
configuration/parameter mismatches, and verifies isolation from
subsequent mutation of the caller's arrays. The source follows that
contract. No hidden forward call is needed to recompute a backward stage.

## 4. Conditional boundedness is mathematically consistent

The linear split uses

\[
 A_0=\begin{pmatrix}-\kappa&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},
 \qquad G=R_4(hA_0).
\]

The general-case call solve_discrete_lyapunov(G.T,I) solves
\(G^\top P G-P=-I\), with the required orientation.
Cholesky(P).T is the correct coordinate transform for the P norm.
The constructor additionally checks a resolved q<1 in that norm.

The four forcing matrices agree with the exact RK4 linear/nonlinear
stage decomposition in the moving-phase theory. Their P norms give
the stated bound for bounded u and globally bounded Call/Risk fields.
Using Risk≤1 is conservative and valid throughout the b box.

For each layer, absolute affine-drive bounds use the lower message
coordinate bounds. The radius is the maximum of initial P norm and
forcing_gain/(1−q) times the forcing bound. The dual coordinate norms
sqrt(diag(P inverse)) correctly bound x and v. Adding max|b| bounds
the margin, while Risk≤1 supplies the second message bound.

This proves the finite-layer induction for fixed finite parameters and
bounded external inputs at macro/substep endpoints. Internal explicit
RK stages need not lie inside the same returned ellipse; the forcing
remains bounded there because the channels have global extensions.
Communication uses macro-step endpoint/start states, so that distinction
does not invalidate the cascade bound.

rho(G) concerns the damped linear split, not the actual nonlinear phase
Jacobian or the network's full Jacobian. Regenerative nonlinear dynamics
and Hopf behavior remain possible. The bound is neither trajectory
contraction nor a gradient-conditioning guarantee.

At a common conditional fixed point with constant external input, the
full network state Jacobian is block lower triangular, with frozen-control
cell Jacobians on its diagonal. Its spectrum is their union. This
conditional local statement requires those actual diagonal blocks to be
stable; the constructor's linear-split check does not establish it.

## 5. Qualification audit and limits

The complete scalar-objective FD test covers all 32 trainable, 8 input
and 12 initial-state coordinates at two widths, including terminal
cotangents for every layer. The direct-target oracle checks the actual
stage arrays as well as endpoint values. Causality and streaming checks
test the architecture's specific timing semantics.

| Saved diagnostic | Result |
|---|---:|
| Direct-target five-coordinate FD | \(4.029\times10^{-11}\) |
| 52-coordinate network FD, width 2e−6 | \(2.782\times10^{-10}\) |
| 52-coordinate network FD, width 1e−6 | \(5.184\times10^{-10}\) |
| Composed streaming gradient difference | \(1.956\times10^{-17}\) |
| Three same-target forward oracle comparisons | bitwise equal |
| Canonical 16 cell steps and saved pullbacks | zero cost inversions |
| Fixed-box constructor inversions | four, separately counted |
| Geometry versus actual-field shape mismatch | \(5.818\times10^{-17}\) |

The synthetic path stays well away from C1 joins. This qualification
does not by itself establish continuous-gradient convergence through
contacts; the separate contact study addresses that issue at single-cell
level. No optimizer, real-data fit, training-time comparison or
large-model performance result was performed here.

**Review outcome:** no missing mathematical chain or timing inconsistency
was found in the specified direct-target shared-clock network. Keep the
boundary-control parameterization, endpoint boundedness scope, and
synthetic-only qualification explicit.
