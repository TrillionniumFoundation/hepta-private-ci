# Removing an already-paid-cost feature: a frozen diagnosis

The source task defines utility as terminal reward minus total undiscounted charges. Its legal-action function, hidden-state dynamics, completed-observation law and future public prices do not use already-paid charges. The READ budget is an independent counter; it is held fixed here. Therefore, for the exact-arithmetic normalized probability law, write the remaining state as q and paid charges as C. At termination, V(q,C)=R(q)-C. If the same identity holds at successors, each continuation value equals sum p[R_future(q')-C-c(q,a,q')]=-C+sum p[R_future(q')-c(q,a,q')]. Backward induction gives V(q,C)=-C+V_future(q); every action receives the same subtraction, so its optimal ordering is independent of C.

The theorem is conditional. Cash-constrained actions, utility curvature in wealth, discounted past expense, charge-dependent transitions and other NDU objectives can invalidate it. The archived Python task also accumulates binary64 charges and computes an edge fee by subtracting the predecessor charge. That rounding can depend on C. Its branch words are only approximately normalized. This experiment consequently retains every original full-state graph node and exact dyadic edge word; it does not quotient the graph or silently replace its numerical objective.

The real network nevertheless takes C directly in public feature X[3]. Its first layer contains the rank-one contribution W1[:,3] C. Setting this column to zero makes the network invariant to this feature for all otherwise equal inputs, including outside the observed sample. That is a representation theorem, not a theorem that the edited network chooses good actions.

Two explicit projections are frozen before replay. ZERO removes that column. CENTER additionally moves W1[:,3] c0 into the bias, where c0 is the exact old-980 KEEP-occupancy weighted mean charge rounded once to binary64. It minimizes the original weighted preactivation least-squares error among constant replacements of this single rank-one feature. Both edits retain the old 85/48/4 architecture and all head parameters. They are crossed with the already-frozen B49 candidate; no head is refit.

All six arms will be evaluated once on the previously disclosed 128 graphs using the captured complete X85 inputs, actual serialized checkpoints, original sigmoid/argmax selector and independent Fraction policy dynamic programming. The no-weight input canonicalization controls distinguish the same mathematical input intervention from an actual stored parameter edit, including rounding differences caused by moving a product into the bias. All changes, adverse outcomes and same-future-state action disagreements will be reported. This is a finite disclosed-data mechanism diagnosis and has no new independent population or real-market claim.

## Completed diagnosis

The protocol and source were committed at `b2c688049668df3b55e3ce4886fa32a2614efad7`; the six actual checkpoint identities and the calibration-only center were sealed at `38c8b79e7045f4a3f060dbaed41a1b277d7a1df3` before the disclosed replay. The center is 0.12634285714285481. ZERO's body displacement norm is 0.49292910014266234; CENTER's is 0.496847719004625. They are reported in their own 48/96-parameter body scope, not the earlier head-only trust region.

Across 59,256 states there are 6,699 groups with different charge words; 5,947 groups spanning 13,605 states have charge differences greater than 1e-12. Every group's other 84 input words are identical. Original KEEP disagrees on actions in 21 IID and 20 OOD groups. Each projected body eliminates all such disagreements for both heads, including groups with only smaller charge differences.

That exact representation repair does not produce consistent utility improvement:

| Arm | IID mean gain | IID win/tie/loss | OOD mean gain | OOD win/tie/loss |
|---|---:|---:|---:|---:|
| KEEP original | 0 | 0/64/0 | 0 | 0/64/0 |
| KEEP zero charge | +0.0008890553 | 3/51/10 | -0.0045933708 | 1/60/3 |
| KEEP centered charge | -0.0058595488 | 2/55/7 | +0.0047123227 | 3/60/1 |
| Frozen B49 original | -0.0036917727 | 7/42/15 | -0.0040610912 | 1/57/6 |
| Frozen B49 zero charge | -0.0009563599 | 8/38/18 | -0.0083776149 | 2/55/7 |
| Frozen B49 centered charge | -0.0078307170 | 9/39/16 | -0.0028667708 | 1/58/5 |

Gains are the exact dyadic full-graph initial utility difference relative to original KEEP, shown as binary64 summaries. They are supplied-law diagnostic scores, not observed trading returns. The worst ZERO loss is -0.3669553181; the worst CENTER loss is -0.1946763987. All adverse outcomes remain in the result. No candidate is adopted.

The no-weight X[3]=0 control and the corresponding physical W1 edit produce identical score words. Centering changes operation order: its no-weight control differs by at most 4.440892098500626e-16 in scores, with zero action differences. This establishes the intervention's mechanism while distinguishing stored weight changes from input overrides.

Deleting a redundant feature makes the circuit invariant, but all four output heads share the altered hidden state. The original heads were fitted jointly with that circuit. The observed stopping and continuation changes show why a representation identity and a minimum-preactivation-error projection do not imply a policy-value guarantee. A safe subsequent repair needs action/value preservation constraints or a separately declared verified selector; the present diagnosis supplies neither a new universal theorem nor a successful deployment candidate.
