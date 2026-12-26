# Missing-feedback action and idle-time invariance

## What the previous experiment leaves unresolved

The frozen original experiment retained all four classes and twelve initializations.
On observed-switch histories, mean accuracy was .82117 at length8 and .59387 at
length16, while the supplied-physics filter reached1.0. A larger development
optimization budget reduced training loss without repairing switching transfer.
The observations therefore contain sufficient information for this simulator;
generalization of the fitted GRU remains the question. These observations motivate
this new study and are development information, not fresh evidence for it.

## The conditional-independence assumption

Let d_t denote the hidden signed mode, f_t a visible flip, a_t a past randomized
action, m_t feedback availability, and o_t the observed sensor value. The original
generator implements d_t=(-1)^f_t d_(t-1), independently of a_t. If m_t=1, the
sensor is o_t=d_t*a_t+Gaussian(0,.03²); if m_t=0, its stored value is zero. Thus,
conditional on the available observations and visible flips, an action with
m_t=0 supplies no information about the mode and has no causal effect on it.

The exact log-odds recursion is

    L_t = (-1)^f_t L_(t-1) + m_t * 2*a_t*o_t/.03².

For this generator, replacing its input history h by

    T_mask(h)_t = [m_t*a_t, o_t, m_t, f_t]

preserves the mode posterior and conditional final-outcome distribution. This
adds no observations; it supplies a task-specific conditional-independence prior.
The raw observation ledger remains unchanged and is retained in full. T_mask
reads only existing action and availability fields, never hidden goal or mode.

## Nuisance invariance is not idle-time invariance

Histories differing only in missing-feedback actions have identical T_mask.
A deterministic masked model must predict identically on this pair, for every
parameter setting. Paired nuisance replacement checks this exact invariant;
it is not additional training data or extra independent confirmation rows.

However, a GRU can move its state even on input zero: biases and gates need not
implement an identity transition. Masking therefore does not force
F(h,zero_event)=h. It also does not force a learned flip map G to obey G(G(h))=h.
Longer masked histories can still drift. More optimization alone does not enforce
either property, so length transfer needs a separately declared intervention.

## Event canonicalization: a stronger declared task prior

This generator has a first calibration opportunity, no later feedback, and at
most one visible flip. Its mode has no independent clock evolution. We can remove
idle events without changing the outcome posterior. T_event retains the masked
first event in slot0, moves the optional visible flip to slot1, and fills slots2
through7 with zeros. Slot1 is zero if no flip occurs. It rejects input histories
outside this declared task contract instead of silently erasing extra events.

All three representations therefore have eight recurrent training steps, identical
410-parameter GRUs, identical examples, factual targets, optimizer and256 updates.
At test length16, event canonicalization still produces eight steps. It explicitly
normalizes elapsed idle time and flip position. This is a supplied representation
prior, not a learned no-op gate, discovered clock abstraction or stronger memory.
It never computes the latent mode, multiplies calibration action by outcome, or
replaces the learned prediction with the analytic filter. The GRU must learn how
the retained action, outcome, mask, flip and candidate action affect its target.

Canonicalization makes original histories differing only in idle duration or flip
position encode identically. Prediction equality is an exact mechanism check.
The eight-step padding is fixed for training-budget comparability. Natural two-
event execution might cost less, but this experiment does not claim that speedup.
Inference cost at length16 differs by design and is reported explicitly.

## A concrete limit: action can matter without feedback

In a different system, let d_t=d_(t-1)*a_t even when m_t=0. Start from known
d_0=+1. Two histories with missing-feedback actions +1 and-1 have identical
T_mask and T_event but opposite final modes and opposite outcomes for final
action+1. No predictor receiving only either transformation can distinguish them;
for an equally weighted pair its best outcome accuracy is .5. Missing feedback
alone therefore does not justify erasing an action. Likewise, idle compression
would be invalid if mode drifted with time or event latency affected the target.

## Interpretation and identity

The original learned MEM semantic decoder is shared within each paired condition.
Any PRED gain would support these representation priors on this synthetic task.
Independent flat executions of both transformed GRUs receive the same encoded
data, initialization and updates; exact equality is expected, so the experiment
cannot establish Cell-over-flat superiority. The priors were derived by the
investigators after observing the earlier failure, not autonomously discovered.

Each encoder has its own compatibility identity. Parents start with bit-identical
parameters but different input-contract profiles; each local candidate retains
its own parent's encoder identity. Switching an existing raw Cell's profile is
not a permitted local kernel-only update under the present bundle rules. This
experiment does not execute that migration or claim production/RSI qualification.

Fresh sources, seeds, paired budgets and criteria must be frozen before official
confirmation. Every model checkpoint must be frozen before any confirmation
generation. All four task classes, failures, hidden-mode calibration and costs
remain in the report. Prior confirmation data are hypothesis-development evidence
only; they are not this followup's independent holdout.
