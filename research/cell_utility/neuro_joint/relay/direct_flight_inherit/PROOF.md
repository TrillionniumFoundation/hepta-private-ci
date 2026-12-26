# Paid history across deployments

## What carries information

A candidate deployment has one double price and one subsequent
singleton. A double price always triggers a payment. At the
30-unit service allocation a successful first payment leaves
enough for the next. Only an accepted double followed by a real
singleton can trigger the learner. Unpaid outcomes and potential
monetary savings are absent from its input. Candidate count K
and future singleton values are reserved for evaluation and
the stated stronger reference.

With a fair independent law or independent fair deployment
shocks, every double gate opens independently with probability
one half. Thus those observations carry no evidence about which
law is in force. Conditional singleton success is respectively
one half or one. A purchased failure identifies the independent
law in this restricted family. A purchased success multiplies
the odds of persistent availability by two. This result requires
the same latent law across deployments and no confounding
mechanism. A joint portfolio shock adds no more independent
draws, and its outcomes have different dependence.

On the independent law the one-bit latch, which closes after
the first purchased singleton failure, has probability (3/4)^i
of remaining open after i candidate deployments. Its expected
singleton attempts after K are 2(1−(3/4)^K). With independent
new deployments this increases toward two while evidence for
a failure accumulates. Repeating the identical hidden labels
cannot improve the probability of discovering that first failure.
Under persistence the latch always stays open and obtains K/2
paid samples in expectation.

## Editable readout

The scalar predictor has starting value 3/4 with four
pseudo-observations. With s successes in t acquired examples,
the edit sets q=(3+s)/(4+t). A half squared loss on outcome z
has derivative q−z. A backpropagated step of size 1/(5+t)
therefore gives (3+s+z)/(5+t), exactly the next edited readout.
The code compares these rational values before any reset and
compares aggregate outputs. A fixed step of 1/4 instead gives
(3q+z)/4. The cold 1/2 prior cannot trigger a singleton at
the fixed proxy price of 15 and cost 11. No unpaid observation
changes a predictor. The evaluator reports the sum of binary
squared errors on bought examples and on all eligible examples.
Those sums have different denominators. The second sum uses
hypothetical outcomes only in evaluation.

## Reordering and exact values

First recurse through paid learner states conditional on seeing
each eligible opportunity. An unpaid refusal absorbs because
scores cannot change and every eligible offer has the same proxy.
An absorbed readout still contributes to the evaluator's
hypothetical score. Let a_t be the probability of purchase at
opportunity t, counting from zero. At candidate i there are
Binomial(i,1/2) earlier eligible opportunities independent of
the paid conditional history. Its unconditional purchase weight is

    A_i = sum_t C(i,t) a_t / 2^(i+1).

For an all-portfolio shock instead take A_i = a_i/2 under
successful conditional outcomes. With conditional success p
and saving y_i, expected incremental net is

    sum_i A_i (p y_i − 11).

The weights do not depend on prices or position identities.
Swapping a larger price from a smaller to a larger weight gains
the product of their two differences. Pairing sorted sequences
and oppositely sorted sequences yields exact extremes. Uniform
permutation substitutes the empirical mean y. Placements without
the two-slot pattern never affect the learner, so all candidate
orders are realizable. The persistent-law term is invariant to
order, so the equal-mixture extremes combine directly.

## Stronger reference

Supply K, the number of remaining candidate positions and the
empirical singleton mean y, with prices hidden in uniform random
order. Conditional on this extra clock, no paid observation can
identify the hidden ordering. The objective ignores price values
as input after payment as well. Under a half prior on each
mechanism, r purchased successes and no failures imply posterior
persistence odds 2^r. The next conditional success probability is

    g_r = (1+2^r/(1+2^r))/2.

Failure makes the remaining independent singletons unprofitable
because all y are at most 15. Let V(k,r) be optimal expected
incremental future net, with k candidate positions left. V(0,r)=0.
The gate opens with probability one half. The optimal recursion is

    skip = V(k−1,r)
    buy = g_r y − 11 + g_r V(k−1,r+1)
    V(k,r) = (skip + max(skip,buy))/2.

This is an exact reference within the additional information
assumptions. A second reference sees the mechanism itself and
achieves K(y−11)/4 for the incremental equal mixture. Neither
assumes future realized availability is visible. The experimental
policies get neither clock nor oracle. The common double and
opening totals are accounted separately.

## Turnover

The evaluator enumerates all reachable retained states across
zero through K successful gates and both possible paid answers.
A fixed-width field distinguishing N such states costs at least
ceil(log2 N) bits. A preinstalled rank code attains this count,
rounded up to full bytes. We include frozen readouts for exact
forecast inheritance. Sending just a recommendation or coarser
equivalence class has different semantics. Send a field and an
equal echo at every transition under scheduler turnover, keeping
the root and the serial state intact. Two separate writes add
sixteen per transition. For optional public naming with the
independent opening predicate, 2N labels suffice, and all are
necessary when every state and predicate pair is possible.
A more restricted activation model may need fewer names. The
codebook, common ordinal, clock agreement, retention policy and
agreement failure costs remain additional. No cross-session
transfer is physically executed here.
