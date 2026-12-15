# Exact witnesses delimiting the auxiliary-step guarantee

These are rational-algebra witnesses, not Torch or neural experiments.
Checker Git blob: 8ffd06d400dadf5a99024e96a272bc32fe7626d4.
Actual retained output: 7f1106be15f8f62feb677933530a57247458473f.

## Historical moments can interfere with no current auxiliary gradient

Use one parameter, beta1=.9, beta2=.999, eta=.001 and eps=1e-8.
The native gradients on two batches are both a=.5.
Auxiliary gradients are -4 then 0. With lambda=.25, the mixed gradients
are -.5 then +.5. No norm clipping is active.

At update two, the bias-corrected first moments are a for the primary state
and a/19 for the mixed state. Both corrected second moments equal a squared.
Candidate tensors are reset from the same actual theta; decay is common.
Therefore

    mixed-primary = eta*(18/19)*a/(a+eps) > 0,
    current_g*(mixed-primary) = 150000/316666673
                             = .0004736842010526318 > 0.

Current h is zero: raw-gradient surgery has no current auxiliary component
to remove. This is a difference in the persistent optimizer histories, which
is why current gradient conflict and candidate-step interference are separate
measurements. The primary candidate is conditional on this arm's history,
not a reconstructed independently trained native path.

## A strictly negative guard can accompany higher finite native loss

Let P(theta)=theta squared/2 and A(theta)=4*P(theta).
At theta=1/5000, g=1/5000 and h=1/1250; mixed gradient is 2*g.
Start both moment states at zero. Use eta=.001, decay=.0001 and eps=1e-8.
There is no clipping. The first candidates are

    p = theta*(1-eta*decay) - eta*g/(g+eps),
    m = theta*(1-eta*decay) - eta*(2*g)/(2*g+eps).

Both are negative and m<p. The extra step d=m-p is already feasible:

    d = -20/800060001,
    g*d = -1/200015000250 < 0,
    P(m)-P(p)
      = 32000900790060001/1600240013000300002500000000 > 0
      = 1.9997563196824028e-11.

Hence the exact projection keeps m despite a finite native-loss increase
relative to p. The guarded gradient is at the original theta; p has crossed
the quadratic minimum. The declared epsilon is nonzero, so increasing a
gradient's magnitude changes even the first normalized AdamW step.

These explicit witnesses support only the local parameter-step guarantee.
They do not imply that the actual media cohort exhibits either mechanism.
Stored finite-step model forwards remain necessary to measure native and
semantic effects. Actual float32 parameters and float64 certificates still
require the reviewed Torch engineering preflight; exact rational signs do
not substitute for that runtime evidence.
