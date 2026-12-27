# Which sparse mechanism changes the answer?

After observing that a fixed Sparse trace is identical to an exponentially
decayed top-12 support, activate two real mechanisms in the same Rust library.
Use full pooled sources before either telecom test. No sensitivity sweep or
target tuning. Keep support only, input drive x/2 and decay 1/2. Compare the
same native zero-threshold baseline with the following six profiles.

* Homeostasis alone: activity decay 3/4, target 12/64, threshold update 1/4,
  clamped to [0,1]. It cannot activate an absent unit by a negative threshold.
* One incoming inhibitory edge per unit, with weight 1 and gain 1/2. Fit the
  most frequent previous active input bit jointly present with this current
  bit from all training episodes. Never connect a bit to itself. Use lower
  index on ties, no edge for no observations. No actions or future labels.
* A deterministic cycle of edges of the same degree as a control, plus the
  same learned and fixed cycle variants with homeostasis enabled.
* A non-neural control: select newly positive bits before repeated positive
  bits, then by coordinate, at most 12. No lagged output for inactive bits.

Test the Rust outputs against an independent integer recurrence and prove
whether the stateful mechanism changes activations. Record the number of
active positions, drift in support, balanced and ordinary accuracy on both
existing panels. Use paired task resampling for the learned combined variant
against raw, unmodified trace, homeostasis-only, cycle plus homeostasis and
newly-positive priority. Precondition for preferring the learned combined
variant: both rates at least as high as raw and all listed controls on both
panels with a strictly positive paired interval against the cycle on balanced
accuracy. Fit with the actual HIA joint editor, score with Rust. This is
frozen between-episode topology, not open-ended evolution or a new holdout.
