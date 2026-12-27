# T5: separate the update direction from its length

## Question fixed before the new fits

T4's unit-propagation arm beat the correct recursive gradient on all 24 families at the same raw learning rate. A posthoc initial-point calculation found almost aligned directions and a mean norm ratio of about 3.98. This motivates T5; it does not establish why T4 differed.

T5 retains four credit methods and evaluates two explicitly different optimizer groups on new seeds 275001–275024. `raw` reproduces the T4 learning rate 1/16. `l2_normalized` normalizes the two-dimensional aggregate training gradient and uses rate 1/64. Comparisons of direction are within the normalized group. Raw-versus-normalized scores have different prescribed step schedules and are descriptive.

The primary endpoint is paired assessment NDU of normalized recursive minus normalized unit. All family values, signs, mean, median and worst difference are retained. Paired percentile intervals resample families independently within each gamma stratum, 10,000 replicates with seed 775001 and linear interpolation at 2.5/97.5 percentiles. They describe the simulated-family model; assessment data remain under the same operator's control.

## First-order statement

Let J be differentiable at theta, g its true training gradient, and h>0. For every vector d with Euclidean norm at most h, Cauchy–Schwarz gives

    g dot d <= ||g|| ||d|| <= h ||g||.

For g != 0, d = h g/||g|| attains equality. For g=0 every first-order gain is zero. A direction from a different credit rule can tie or lose at this same point. This does not order final values along different finite-step trajectories; it also does not transfer a training-model gradient to the assessment objective.

If J has L-Lipschitz gradient along the step, its finite change differs from g dot d by at most L||d||^2/2. T5 does not assert a global L or a uniform finite-step superiority theorem. It records actual initial/final values and directional diagnostics.

## Finite model bounds

The copied model uses |c|<=0.2, |terminal|<=0.2, beta=0.6 and |gamma|=0.15. Inductively |z|<=1 implies |F(c,z)|<=0.95, hence all recursively evaluated values stay within one. The continuation derivative k=0.6+2 gamma z lies in [0.3,0.9].

The stationary policy is (1+theta_s)/2 for action one. Its local derivative term is one half the reward difference plus k times one half the continuation-value difference, so each absolute component is at most 0.2+0.9=1.1. In unit propagation, the occupation mass at each time is one; over H=10 the absolute gradient bound is 11. Correct recursive and fixed-discount propagation have smaller mass. Averaging coordinates for shared broadcast also preserves this bound. The guard 12 has no role as a fitted hyperparameter.

## Actual fixed-point control

Both optimizer instances use the same fixed ELF and the unmodified T4 native wrapper/journal. Each gets an explicit protocol copy with one top-level immutable selected learning rate; no call mutates that rate. Each optimizer has its own sequence, trace, fsynced intent/return journal and receipt. Their 9,216 calls each sum to 18,432; the 20 preparatory scalar calls are reported separately.

For normalized nonzero gradients, the target raw step length is S/64, where S=2^32. The execution gate compares integer squares:

    (S/64 - 4)^2 <= delta[0]^2 + delta[1]^2 <= (S/64 + 4)^2.

For a zero gradient it requires exactly zero. This gate does not depend on rounding a floating-point norm. Delta clipping or parameter projection in the normalized group aborts the run and retains the failure.

In real arithmetic, input rounding contributes at most h/(2S) per component and the toward-zero multiplication contributes less than 1/S. The normalizer itself is binary64; the integer gate checks the actual resulting step, so the experiment does not assume that the real-arithmetic bound is a proof about Python's normalizer.

With 48 accepted nonzero steps, the triangle inequality bounds the total parameter displacement by

    48 * (1/64 + 4/S) = 3/4 + 192/S < 3865470566/S.

Starting from zero, every coordinate therefore remains inside the declared approximately 0.9 box when these controls hold. Zero steps only reduce that bound. The per-component delta cap 1/32 is larger than the accepted step norm. Thus a completed normalized arm has controlled lengths and neither clipping nor projection. The raw group retains and reports both effects as part of reproducing the raw optimizer.

## Scope and retention

All 192 fits and native receipts are saved before generating the 32 assessment worlds per family. There is no replacement of seeds, pruning of outcomes, post-result rate change, adoption signature or production nonlinear-NDU registration. Native execution updates Q32 parameters; forward and credit calculations remain Python. Per-method CPU/wall includes the independent derivative diagnostics and is not a claim of equal FLOPs or complete lifecycle net benefit.
