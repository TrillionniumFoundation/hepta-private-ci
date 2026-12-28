# Independent review of the finite future-value reference

Status: GO for the declared exact finite-model reference. Root independently read both Python sources, the theory and the actual qualification JSON. No additional model run or D/E access was performed in this review.

The reviewed planner SHA-256 is `4ccfb2d27bdc598f668f8b8e34ed3b2d1a8ea62f8f11acec097189e4ad6837fb`; the qualifier is `d4d0c6358043827cf6367974b050aa82a180e84e1c1f8560fabf3fe0eaea3530`. The actual result binds those files and protocol `489545226fca86bb85c83d82d00582b0bb16e512863408148a1a34c8ce7f133c`.

## Information and state semantics

The posterior is over hidden tag and ideal first/latest memory. The actual controller memory is separate. Prediction updates only hypothetical ideal states under the predeclared passive external kernel. Paths are aggregated by the observable pair `(observation, payload)` before a future minimum is taken. The action-dependent actual memory is carried through each recursive branch. An event label is never supplied to the policy. This realizes the stated finite closed-loop information structure.

The independent oracle enumerates latent paths and entire deterministic policies indexed by visible histories. For a fixed initial state and deterministic policy, past actions and the current actual memory are determined by that history. This is sufficient for the declared problem; it is not an oracle which chooses independently on unobserved paths. The oracle uses separate literal transition and loss functions. It shares immutable input type definitions and the declared cost constant, not the planner's prediction, recursion or scoring function.

The zero-extra-stage moment expression correctly agrees with expected paired-state squared error and paired-validity error because invalid memory values are exactly zero. The explicit calls preserve the empty-WRITE versus nonempty-WRITE distinction. This is mathematical equality for the specified exact model; it does not assert NumPy bit identity at near ties or sufficiency of seven moments for a general future belief.

## Qualification and resources

The recorded nine cases cover three declared models and horizons 0/1/2. All 27 root-action costs agree exactly with 2,529 enumerated policy trees over 38 counted latent paths. Informative observations change the preservation example from RESET at h=0 to HOLD at h=1, while merged noninformative observations keep RESET. Zero discount reduces to immediate scoring. Ten invalid-input or budget cases reject, with the original immutable inputs unchanged.

The largest observed decision count is 43, live posterior atom count 16, and registered scalar result width 30 bits. These are narrow counters. Work units do not count every sorting, dictionary, gcd or arithmetic operation, and the bit counter checks selected stored arithmetic results rather than every transient Fraction intermediate. Python traced allocations exclude preexisting inputs and do not establish a native codec or a hard physical CPU/RSS limit. The theory separates logical support from total implementation memory; the checkpoint-bit wording is being made explicit without changing executed code.

This is a complete finite correctness slice, not an implementation of the scale-mixture predictive kernel, a new D performance result, a native HIA controller, or production owner integration. The scale adapter still needs a declared future payload model, predictive approximation, full resource accounting and independent qualification before a new development stream is opened.
