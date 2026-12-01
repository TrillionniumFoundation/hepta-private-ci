# Pre-unblinding supplement after an incomplete scientific execution

This is a separate, explicitly amended analysis of retained observations. The
original 8192-world protocol remains INCOMPLETE_UNKNOWN_SUFFIX. Its
all128-batches requirement, original sources, candidates and result identity are
not changed. No completion claim is made for that original study.

The sole planned observation set is the entire contiguous already-persisted
prefix batches000--102: IID4096 and OOD2496, with all four frozen heads.
No result-dependent arm, world, prefix, alpha, bound or statistic selection is
allowed. No outcome has been decoded for this supplementary analysis at protocol
preparation. The unavailable suffix103--127 is not retried.

## Mean hypothesis

For a declared domain and contrast, let D_i be the original represented binary64
paired difference and B the original deterministic source bound. Under the
null E[D_i | F_(i-1)] <= mu and D_i in [-B,B], set

E_n(mu) = sum_rho w_rho product_i
          (1 + rho (D_i - mu)/(B + mu)).

Use mu equal to the exact value of binary64 1e-8, rho=(1,1/2,1/4,1/8),
and weights=(1/2,1/4,1/8,1/8). Each factor is nonnegative since mu>-B;
its conditional mean is at most1. Each product, and their fixed mixture,
is a nonnegative supermartingale starting at1.

The original exact integer mixture kernel is reused unchanged. Only the
supplement's sample-count rule and reporting wrapper are new.

## Bad-tail hypothesis

Set Z_i=1{D_i < exact(binary64(-0.05))}. For p0=1/100 and
r=(0,1/4,1/2,3/4), use

M_n(p0) = sum_r w_r product_i r^(Z_i)
             ((1-r*p0)/(1-p0))^(1-Z_i).

For a conditional bad probability p_i>=p0, the expectation of one factor is

p_i*r + (1-p_i)*(1-r*p0)/(1-p0)
= 1 + (p_i-p0)*(r-1)/(1-p0) <=1.

Thus M is another nonnegative supermartingale. At n observations with k bad
outcomes and p0=a/q, each component has common denominator
[4(q-a)]^n and numerator [rnum(q-a)]^k [4q-rnum*a]^(n-k).
The absent-zero-factor convention is 0^0=1; if k>0 the r=0 component is zero.

## Error statement and adaptation limits

Ville's inequality bounds P(sup_n E_n>=160) and P(sup_n M_n>=160)
by1/160 under their respective nulls. The implementation rejects only on
strict >160, which is conservative at equality. A union bound over two
domains, two contrasts, and two hypotheses gives1/20. Correlation between
contrasts or domains does not invalidate that union bound.

For a *fixed* sequence of predeclared e-processes, selecting a prefix by
storage availability or even by other data does not create a rejection
outside the event sup_n process_n>=160. This is a pathwise inclusion,
not a claim that every metadata-dependent index is a stopping time. It does
not permit choosing the process itself, alternative weights, hypotheses,
candidate or comparison after inspecting these outcomes. It also does not
justify dropping interior observations, reordering worlds or conditioning
the probability statement on having passed a collision screen.

Sampling assertions remain conditional on the original trusted independent
entropy/PCG construction and frozen domain generator. Under independent
identically distributed worlds, the conditional hypotheses reduce to ordinary
population-mean and bad-tail-probability hypotheses. The arithmetic does not
prove physical independence or generalization to live financial data. A
collision abort without resampling is treated as no claim in the unconditional
experiment; no stronger conditional-on-no-collision confidence is asserted.

The empirical gate remains that no retained primary D is below represented
-0.05. It does not mean that no D is negative, nor that future loss is impossible.
Failure to reject is not proof of no improvement. This protocol does not
resurrect the incomplete original full-family result.

## Primary references

- Waudby-Smith and Ramdas, Estimating means of bounded random variables by
  betting, arXiv:2010.09686, https://arxiv.org/abs/2010.09686.
- Howard, Ramdas, McAuliffe and Sekhon, Time-uniform, nonparametric,
  nonasymptotic confidence sequences, Annals of Statistics49(2),1055--1080,
  https://arxiv.org/abs/1810.08240.

The displayed special-case formulas are derived here, rather than represented
as a reproduction of the authors' exact implementation.

