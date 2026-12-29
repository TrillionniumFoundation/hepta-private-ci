# The fixed two-layer event stem is a contracting cascade

## Scope

The continuous two-layer model has a 256-coordinate recurrent state. Consider
two trajectories with the same fixed parameters and external event features,
but different initial states. Layer 1 receives layer 0's current-event output;
there is no upper-layer-to-lower-layer recurrent edge. Stored binary64 constants
are interpreted as exact real numbers and transcendental functions over the
reals. The source is `tools/cells/native_event_stem/reference.py`, SHA-256
`b1b2706ea6523f7d0db6eb33173f24e11763cba0a389061ce6cc860a983d8d5b`.

This extends `STEM_STATE_INVARIANCE.md` by accounting for layer 1's controls
changing when layer 0's state changes. It does not cover feedback through
external features, changing weights, new kernels, or the rounded native map.

## Scalar flow and control sensitivity

For channel state `(b,a)`, clipped call/put/hit values `c,p,h` in `[0,1]` give

\[
\dot b=-\tfrac34 b+\tfrac{3h}{16}a+\tfrac{9c+27p}{64},\qquad
\dot a=\tfrac12-(\tfrac12+h)a.
\]

The earlier proof gives the invariant square `[0,1]^2` and logarithmic infinity
norm at most `-1/2`. Event duration lies between `1/20` and 1. At fixed controls
the channel therefore contracts by at most `q=exp(-1/40)<r=40/41`.

The global drive sensitivities satisfy `L_c<=6`, `L_p<=3`, `L_h<=3/4`.
For the call expression, put `y=max(offset-drive,0)` and `z=exp(-y)`, and denote
the three positive source coefficients by `A,B,C`. Its derivative before
clipping is bounded by `7A+16B+2C<6`: `z`, `1-z`, and
`|(1-4y)exp(-4y)|` are at most 1. Clipping and `max` are nonexpansive.
The put derivative is `-9y exp(-3y)`, bounded in magnitude by `3/e<3`.
Both hit branches have derivative magnitude at most `3/4` and join continuously.
The one-sided derivative bounds also give Lipschitz continuity at branch points.
The companion script checks the inequality for the exact stored coefficients.

Changing drive by `delta` changes the vector field by at most `(9/4)|delta|`:
the first component is bounded by `(3/16)(3/4)+(9*6+27*3)/64=9/4`, the second
by `3/4`. Contractivity and variation of constants imply an event-endpoint drive
sensitivity at most `9/4`. The vector field has infinity norm at most 1 on the
invariant square. Duration has sensitivity at most `19/80` to the affine time
input. Splitting state, drive and time differences consequently gives

\[
\|F(s,d,t)-F(\tilde s,\tilde d,\tilde t)\|_\infty
\le q\|s-\tilde s\|_\infty+\tfrac94|d-\tilde d|
+\tfrac{19}{80}|t-\tilde t|.
\]

## Two-layer recurrence

Let `e_l(n)` denote each layer's state difference after event `n`, in infinity
norm. Matrix norms below are maximum absolute row sums. RMS normalization has
Euclidean Jacobian norm at most `1/sqrt(epsilon)` and infinity-norm Lipschitz
constant at most `8/sqrt(epsilon)<8008` for the exact stored epsilon. Put

\[
R_0=6|\alpha|\|W_{0,\mathrm{out}}\|_\infty,\quad
K_1=8008\left(\tfrac94\|W_{1,\mathrm{drive}}\|_\infty
 +\tfrac{19}{80}\|W_{1,\mathrm{time}}\|_\infty\right),\quad K=K_1R_0.
\]

Layer 0's controls and gates depend only on the common external event. Its
gated readout differs by at most `R_0 e_0(n)`. Hence

\[
e_0(n)\le q e_0(n-1),\qquad e_1(n)\le q e_1(n-1)+K e_0(n).
\]

Induction using the current-event layer-0 state gives

\[
e_0(n)\le q^n e_0(0),\qquad
e_1(n)\le q^n\bigl(e_1(0)+Kn e_0(0)\bigr).
\]

This polynomial transient tends to zero. Large `K` makes finite-horizon bounds
conservative. The companion script computes `K` from original frozen Q40
parameters without model execution; its count uses `r^n(1+Kn)` and describes
a sufficient analytical bound, not measured memory capacity.

For `K>0`, define `w=(1-r)/(2rK)` and the norm
`max{||s_0||_infinity,w||s_1||_infinity}`. Its one-event Lipschitz constant is
at most `r+wKr=(1+r)/2=81/82`. For `K=0`, use the ordinary infinity norm with
constant `r`. The positive weighting does not imply fast contraction in every
original coordinate.

## Output and memory implications

Layer 1's gate sensitivity is at most `8008 ||W_1,gate||_infinity / 4`.
The boundary readout magnitude is at most `15/4`. Thus the final hidden-output
difference is bounded by

\[
\left[1+\tfrac{15}{16}|\alpha|\|W_{1,\mathrm{out}}\|_\infty
 8008\|W_{1,\mathrm{gate}}\|_\infty\right]R_0e_0(n)
 +6|\alpha|\|W_{1,\mathrm{out}}\|_\infty e_1(n).
\]

Each fixed affine head inherits forgetting by its matrix norm. A common reset
sets all recurrent coordinates to the same value and removes all preceding
initial-state differences immediately. Uniform contraction on the compact
invariant box gives a unique bounded state for an infinite common input
history, by taking limits of starts progressively further in the past.

This does not preserve arbitrary old information indefinitely. A MEM family
requiring persistent retention needs a specified storage/retention mechanism;
naming an affine head MEM cannot provide it. Relevant comparisons include
distractors, resets, interference and explicit storage costs, separately from
tests with external feedback or plastic weights.

The native map contains rounding, polynomial approximations, guards and
clipping. A uniform transition-error bound would permit a perturbed-cascade
bound with a nonzero floor. Finite endpoint tests do not supply that bound.
No native global-contraction, task-superiority or RSI conclusion follows here.
