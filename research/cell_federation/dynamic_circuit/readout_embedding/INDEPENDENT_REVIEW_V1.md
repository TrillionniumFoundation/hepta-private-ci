# Independent static review of the sparse readout embedding

## Source and scope

The reviewed note is sparse-readout-circuit-embedding-v1.md, 5,800 bytes, SHA-256 c3adc268c593e72a567e1501d75d3b8435dca534bf9837aee0319ac80ee0ed38. It was read completely. This review performs algebraic reasoning only: no source import, numerical control, model call, circuit transition, or performance experiment was run.

The stated construction is correct under its explicit fixed-query, fixed-readout, weighted-norm conditions. It establishes that a contractive internal state map can have any already supplied measurable box-valued readout as its fixed point. It does not establish how to learn or cheaply evaluate that readout.

## Fixed point and drift

Interpret C as the nonempty closed bounded axis-aligned box onto which the note clips. For positive finite weights w, coordinate clipping is nonexpansive in the weighted maximum norm. The componentwise condition |A|w <= kappa w gives ||Az||_w <= kappa ||z||_w. Therefore the displayed map is a self-map of the complete box and is kappa-contractive for 0 <= kappa < 1. Substitution of s = h(x) gives h(x), proving the claimed unique fixed point.

This holds for any prescribed finite sparse edge set whose coefficients obey the weighted row bound. Nonzero couplings can be scaled to satisfy it; A = 0 is also allowed. The construction does not assert that the current native four-cell profile implements these affine centered maps.

For fixed A, C, w, and the same query x, the difference before clipping is exactly (I-A)(h'(x)-h(x)). The whole-map bound (1+kappa)||h'-h||_w follows. The fixed-point difference is exactly h'-h. The distinction between a uniform whole-map budget and an L2 statistical approximation bound is necessary and correctly retained.

If A also changes, one valid decomposition is

    (I-A')(h'-h) + (A'-A)(s-h).

The additional term depends on the full state-domain radius relative to h; the fixed-A bound alone is insufficient. Changes of query, clipping box, or profile likewise need their own binding and budget.

## Statistical and physical errors

For one fixed estimator and query during synchronous execution, the recurrence e_(t+1) <= kappa e_t + epsilon_n gives the displayed geometric error b_n. The conversion ||z||_2 <= ||w||_2 ||z||_w is exact as an inequality. Applying Minkowski in the joint L2 space of the training data, evaluation input, and any allowed execution randomness gives

    E||s_t-f*||_2^2 <= (sqrt(r_n) + ||w||_2 b_n)^2.

No independence or orthogonality is required. The cross term is essential. Projection of an estimator onto C cannot increase its Euclidean distance to a target in C.

The stated fixed-K sufficient conditions for consistency are valid. At kappa = 0, the zero-iteration case is the original state, and one step removes the initial-state term. For growing K or changing weights the actual condition includes ||w||_2 b_n -> 0; the note correctly refuses a dimension-free inference from a maximum-norm error. If kappa itself approaches one, its denominator must also remain in the error account; the fixed-kappa statement cannot be transplanted unchanged.

Nothing in this proof transfers the synchronous fixed-map recurrence to delayed updates or edits in flight. The note correctly separates the asynchronous coverage, parameter age, state age, common norm, and drift hypotheses.

## Cost interpretation and two clarifications

O(K+|E|) is the count of scalar arithmetic operations for one sparse circuit iteration after h(x) is available. O(|E|) is the corresponding state-message count under that representation. These are not bit-complexity, latency, throughput, or learning-cost guarantees. Evaluating h and obtaining the needed query data can dominate this cost.

Two wording clarifications would make the contract exact without changing the theorem:

1. State explicitly that C is a closed bounded box. Clipping to interval endpoints and the completeness argument already imply this interpretation; an open box would not support the stated projection/completeness argument.
2. The neighbor readout refresh is required whenever the value h(x) changes, including a new external query under unchanged model parameters. “Once per readout change” should not be read as “only once per model update.” Concurrent queries require their own bound readout and state contexts.

These are explanatory clarifications, not a counterexample to the mathematical construction under the stated interpretation.

## Engineering boundary

Supplying h(x) embeds the answer into the state dynamics. The proof separates internal contraction from representational capacity but provides no free method of obtaining h. It neither proves universality of the existing Memory features nor resolves multi-teacher identification, task labels, source permissions, useful-work rewards, online deployment, or training speed. A native implementation would need its own numeric profile, error bound, identity binding, and real execution checks. The note explicitly retains those boundaries.
