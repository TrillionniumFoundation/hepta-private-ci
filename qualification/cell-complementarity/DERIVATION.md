# Mechanism derivation and limits

This note adds reasoning to the frozen task; it does not change its data,
optimization budget, seed list, confirmation contrasts or integration candidate.

## 1. Complementarity concerns information, not software object count

Let G and D be independent fair signs. Action a succeeds exactly when G=aD, so

`1{G=aD} = (1+aGD)/2`.

For separately generated goal and dynamics observations I_G,I_D, define true
posterior means m=E[G|I_G] and p=E[D|I_D]. Under the specified independent-source
model, conditional independence gives

`E[success | I_G,I_D,a] = (1+a*m*p)/2`.

The Bayes action is sign(m*p), with arbitrary fixed physical-action tie breaking,
and conditional optimal success is `(1+|m*p|)/2`. If the source observations are
also independent marginally, expected optimal success is

`1/2 + (1/2) E|m| E|p|`.

Either erased source makes its posterior mean zero and returns chance. The mixed
derivative with respect to the two expected reliabilities is positive: the sources
are complementary for this objective. This does not require two separately deployed
cells. A monolithic implementation of the same conditional product is equivalent,
which is why the independently trained flat-kernel control is mandatory.

The learned probabilities need not equal true posteriors. Their NLL and decision
performance must therefore both be reported. The new deterministic expected-match
CTRL rule is a task-derived product, not the prior fixture's sum of margins and
not a learned NDU controller. Erasure studies hold the computation in place;
they do not measure actual computational savings from removing a component.

## 2. Exact visible-information filter

For observed calibration Y=d*a+epsilon, epsilon~N(0,sigma^2), the log likelihood
ratio for d=+1 versus d=-1 is `2*a*Y/sigma^2`. A known flip swaps the two mode
hypotheses, negating their log odds. Missing feedback supplies no likelihood term.
Thus, with availability m_t and flip c_t in {0,1},

`L_t=(1-2*c_t)*L_(t-1)+m_t*2*a_t*Y_t/sigma^2`.

This is obtained from visible action/outcome/availability/flip fields. No latent
mode or final label is necessary. Its outcome probability for a proposed action is
`P(y=+1|history,a)=(1+a*tanh(L_t/2))/2`.

The baseline is explicitly supplied this transition and sensor law; the generic
GRU is trained from examples. Consequently a filter advantage can diagnose an
available-information/representation problem, but cannot establish a fair gain
from an untrained algorithm over a learner without accounting for that prior.

In hidden_mode, L begins at zero and receives no observation updates; visible
events cannot reveal the independent initial sign. In hidden_goal the cue is
independent of the actual goal. Either case imposes the exact .5 success boundary
for any policy based only on the declared visible data, in expectation over the
unobserved fair sign. Finite observed accuracies may fall on either side of .5.

## 3. Switching has a state-update requirement beyond fixed-mode retention

An exact two-state representation requires an idle update that preserves belief,
and a flip update that is an involution. With state encodings h_+,h_-, the desired
relationships are `F_idle(h_+)=h_+`, `F_idle(h_-)=h_-`, `F_flip(h_+)=h_-`,
`F_flip(h_-)=h_+`. Low supervised loss at a finite training horizon does not prove
these relationships, particularly after new nuisance sequences or longer delays.

The retained development results illustrate this gap. Observed-switch PRED training
NLL fell from .7566646674 to .0071492718 with256 updates, and to .0001947850 with
1024 updates. Held-out development success remained approximately .51-.56, whereas
the visible-information filter succeeded on all those observable-class episodes.
These are development diagnostics, not new confirmation samples.

## 4. What a fixed-point HIA filter would have to preserve

The sign-flip operation is non-expansive, not strictly contractive: it must preserve
old information. With a declared non-expansive clip and per-update quantization
error <=epsilon, a finite T-step comparison gives
`|Lhat_T-L_T| <= |Lhat_0-L_0| + T*epsilon`.
Since tanh(L/2) has derivative at most1/2 in magnitude, outcome-mean error is at
most half that bound. Action agreement additionally needs an explicit positive
decision margin; near a tie it does not follow from small numeric error alone.

This finite error argument does not prove learning quality, arbitrary unbounded
history, owner persistence or RSI. A future HIA implementation must bind input
ranges, saturation/rounding, full state semantics and the actual consumer version.
