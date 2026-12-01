# Full-policy validation under an exactly row-normalized stored law

This is a different evaluated law from the represented native weighted DAG.
The actual neural policy maps and every full State (including charge words and
ordered successful-observation history) remain fixed. Only the environment law
used to evaluate those fixed policies changes. No candidate may change T, C,
the public schedule, or the construction of the 43 public, 33 mass and 9 bank
input features in this comparison. Learned W1/b1 and output-head weights may
change the fixed policy map; the physical feature program is unchanged.

For each stored transition row T_i, define Tnorm_i = T_i / sum(T_i), with the
sum and division interpreted in exact real arithmetic of stored F64 words.
For each decoder row C_i define Cnorm_i in the same way. Public reliability r
and failure probability f are stored F64 numbers interpreted exactly;
1-r and 1-f mean their exact complements in this evaluated law. Each action
edge retains the original represented fee word RN(next.charges-state.charges).
This defines a normalized finite-horizon model, not the true market or a
continuum CTMC discretization-accuracy claim.

## Positive path-weight comparison

Let every exact transition row sum be in [a,b], a>0, and every exact decoder
row sum be in [cmin,cmax], cmin>0. These are row-sum extrema, not entry extrema.
A path containing k transitions and m successful observation likelihoods
changes its raw weight, after row normalization, by a multiplicative factor
between b^-k*cmax^-m and a^-k*cmin^-m. A decoder likelihood is a nonnegative
mixture over the two noisy labels, so the same decoder row-sum bounds apply.
Failure events are independent of the latent process and cancel when
conditioning on the recorded successful history.

At a decision state let m be the number of successful observations and let ell
be the tick of the last successful observation, or zero for an empty history.
The exact raw-table program normalizes at those observations and then carries
raw mass forward without another normalization. Its denominator is therefore
the raw likelihood of that history at tick ell, not at the current tick.

For the raw endpoint mass Praw at deadline H=6, the normalized conditional
endpoint probability Pnorm satisfies

  (a^ell*cmin^m)/(b^H*cmax^m) * Praw
    <= Pnorm <=
  (b^ell*cmax^m)/(a^H*cmin^m) * Praw.

For an observation completed at k=current_tick+1, let qraw_y be the exact
raw-table success-branch weight (1-f)*predictive_raw_y. Its normalized weight
qnorm_y satisfies

  (a^ell*cmin^m)/(b^k*cmax^(m+1)) * qraw_y
    <= qnorm_y <=
  (b^ell*cmax^m)/(a^k*cmin^(m+1)) * qraw_y.

The failure branch is exactly f in both laws. A continuation with no completion
has a single deterministic branch of mass one. The two normalized success
branches additionally sum exactly to 1-f. These bounds permit a decoder whose
two exact row sums differ; equal row sums are a simplifying special case.

The inequalities follow by applying positive lower/upper factors separately
to the numerator path sum and to the history denominator, then dividing
positive quantities. They do not claim that raw and normalized state masses
are equal. Conditioning can depend on the whole ordered history, which is
retained by State; elapsed time alone is insufficient.

## Numerical bridge from the executed raw program

The pre-existing exact-rational gamma recurrence proves the X83 raw endpoint
absolute error below 2^-41 under the explicit admitted range. A separate
frozen recurrence here checks all 56 (k, history) patterns: k=1..6 and at most
three observations selected from 1..k-1. It propagates the original positive
mass envelope, then includes one further likelihood, a 33-term sum and the
two operations forming the success branch. Its declared absolute branch
error bound is 2^-39; the independent certificate must prove a strict bound
below it before use.

In particular, this bound is not inferred from an observed model error.
Use outward intervals around the computed raw scalar before multiplying by
the path-ratio factors. Intersect only the resulting normalized-law interval
with its proven range [0,1] (or [0,1-f] for a success branch). Do not clamp
the raw-table mass to the probability simplex or relabel a raw-DAG result.

## Support preservation

The current typed range has exact T row mass in [1-2^-30,1+2^-30] and decoder
entries at least 1/128. Over at most six steps the exact raw predictive
likelihood is greater than 1/256. The certified numerical envelope leaves the
computed likelihood greater than 1/512. For a binary64 f<1, RN(1-f)>=2^-53.
Both computed successful branches are therefore positive normal numbers,
well away from underflow; the normalized branches are positive as well.
The unchanged failure word f is positive in both laws or zero in both.
At f=1 both successful branches are exactly zero in both laws. Thus enumerating
the native positive support covers this normalized law. This lemma would not
cover an epistemic uncertainty set that assigns new mass to currently zero
branches, nor a proposal that changes failure probability.

## Coupled full-policy difference with probability intervals

Let B and C be the fixed actual baseline and candidate policies, and use the
same normalized law for both. Compute outward intervals for VB and VC under
the normalized probability bands and shared terminal belief band.
For equal selected terminal actions Delta is exactly zero. For equal selected
continuation actions, the identical immediate fee cancels and

  Delta(s) = sum_j p(s,j) Delta(j).

For changed actions use

  A_B(s) = Q_B(s,C(s)) - V_B(s)
  Delta(s) = A_B(s) + sum_j p_C(s,j) Delta(j),

with no continuation sum when the candidate terminates. Opposite terminal
classes use the shared posterior expression, rather than subtracting two
independent reward intervals. Intersect this coupled enclosure with
[VC]-[VB]. Probability-band dependencies may widen the result, but do not
invalidate it: the actual normalized law is a member of the enclosing set.
Negative one-step A is not a rejection rule. Accept only when all generated
states have a nonnegative final lower bound and the declared root/cost
condition passes. Any unresolved value is non-admission.

This document defines the proof obligations and evaluated law. It does not
claim that a full native normalized-law tool or any new candidate has passed.

The offline kernel may intersect a raw scalar enclosure with the proven raw
nonnegative half-line. It never imposes a raw upper bound of one. The probability
upper bound is applied only after the row-normalization factors.
