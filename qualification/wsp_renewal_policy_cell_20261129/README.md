# Renewal policy-cell audit — unexecuted draft

**Status at publication: NO_NEW_EXPERIMENT_RUN.** The local executor disconnected
before the first numerical self-check and before this protocol was sealed.
This commit preserves a reviewable implementation and fixed prospective rules.
It contains no new model result, no newly executed optimizer, and no production edit.
The original local draft was reconstructed from the reviewed source after the
disconnect; this Git commit is the authoritative version for any future attempt.

## Concrete question

Five actual renewal-policy checkpoints have an 85 -> 48 -> 4 network.
Their last layer contains 147 Continuation Q coordinates and 49 Belief
coordinates. Earlier full teacher-score fitting improved its surrogate yet
lost task utility and failed tail gates. This audit asks whether a small
local decision change is geometrically accessible, then measures the
unintended changes caused by sharing the same weights across states.

The actions are STOP, WAIT, READ, REPAIR, SUBMIT_0 and SUBMIT_1.
These are not Call/Put channels. The learned Belief score ranks terminal
actions; terminal utility itself uses the fixed own-law deadline posterior.
The complete original graph includes branches not visited by the old policy.

## Mathematical scope

For fixed augmented hidden row h, an output change dy has minimum head
Frobenius norm ||dy|| / ||h||, attained by dy h^T / ||h||^2.
Q-Q and Q-STOP equalities have elementary projections. Q versus a Belief
terminal score reduces to minimizing

    f(t) = (s*tanh(t/2)-q)^2 + (t-z)^2,  s in {-1,+1}.

Writing u=tanh(t/2) gives

    f''(t) >= 11/6 - 2*abs(q)/(3*sqrt(3)).

Thus abs(q)<11*sqrt(3)/4 is a sufficient strict-convexity condition.
The feasible vertical projection has radius R0=abs(s*tanh(z/2)-q), which
bounds the global minimizer to [z-R0,z+R0]. The implementation uses 64
bisections there. Outside that sufficient regime it returns UNKNOWN.
It never substitutes a single arbitrary local root for a global minimum.

The minimum over all incumbent-positive-occupancy states and competitors
is the real-arithmetic first-divergence boundary infimum if all pairs are
resolved. Numerical roots here are estimates, not outward-rounded
certificates. Lowest-index ties may make the boundary unattained.
A profitable pairwise equality can be beaten by a third action and is
not by itself a useful policy repair. STOP cannot strictly beat both
opposite terminal scores while they remain legal.

## Causal controls and actual edits

Old-policy Q is computed from the incumbent's complete DP values.
For an ideal one-node action override on this finite DAG, utility change
equals old occupancy times old-policy advantage at that node.

The two actual edit families raise either one continuation logit or one
Belief logit through a rank-one row update. Selection is fixed by smallest
constructed norm, then greatest ideal gain, then indices. There is one
candidate per family and parent, or ABSTAIN. A reversed edit is retained
as a negative control. Exact represented-F64 radius and protected rows
are checked before any candidate assessment.

An edit targeting h changes every other state h' by
dy(h') = dy(h) * <h',h> / ||h||^2.
Consequently, an ideal local benefit does not guarantee global benefit.
Full candidate occupancy and hard-policy DP quantify this interference.
The incumbent performance-difference identity is checked independently
of the original optimal-policy gap identity.

## Reproduction contract

The original protocol, loader, models, graphs and hidden-cache slices are
hash-bound. Only original GEN data are used: 32 worlds per parent.
No fresh world generation, held-data selection or hidden-encoder training
is part of this study. This is a new current-runtime numerical study,
not a claim that the historical CPU7/MXCSR binary qualification was rerun.

When an executor is available, use a new output directory:

    python -B run_policy_cell_audit.py \
      --output /tmp/renewal_policy_cell_attempt001 \
      --inputs /tmp/hepta_renewal_recovery_4cbd279448f3/inputs \
      --pinned /workspace/scratch/4cbd279448f3/wsp_literature/renewal_recovery/pinned \
      --original-protocol /workspace/scratch/4cbd279448f3/wsp_literature/renewal_recovery/PROTOCOL_FROZEN.json

Do not interpret publication as numerical verification. Python parsing,
the small numerical controls, actual checkpoint forwards, full DPs,
runtime cost, candidate bytes and outcomes remain unexecuted.
Repository-wide just fmt could not be run because the executor is
unavailable; no Rust source is changed.

Prior evidence is in PRs #6873, #6951 and #6984. This draft adds
first-divergence geometry and local-versus-shared-weight causal diagnosis;
it does not repeat their absolute teacher-score fitting or assert
overall impossibility of editing all 196 coordinates.
