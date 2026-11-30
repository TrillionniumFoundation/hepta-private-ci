# Exact arithmetic and finite-state reachability scope

Let every input to a layer be represented as an integer vector h divided by 2^e. Write the F32 coefficients as integer W and b divided by 2^k, where k is a common nonnegative grid exponent. The exact preactivation is

    (W h + b 2^e) / 2^(e+k).

Suppose an absolute integer envelope H bounds every component of h. Then each output's numerator and every partial sum, under any ordering of its products and bias, are bounded by

    B = |W| H + |b| 2^e.

If B <= 2^24 and e+k <= 149, with nonnegative grid exponents as used here, all individual products, bias terms and intermediate sums are exactly representable as finite binary32 numbers. A product followed by an addition and a fused multiply-add therefore both return their exact real value. ReLU preserves the grid and the envelope. Induction across the three layers establishes exact logits for every integer input in the declared domain. Zero signs can differ without changing lowest-index argmax; bitwise equivalence of signed zeros is not asserted. The implementation rejects a network when this sufficient envelope does not establish the condition. Rejection is not evidence that a network's decisions are incorrect.

Integer matrix multiplication is guarded by a pre-product bound below 2^40 before it runs. The retained exact envelope is much smaller, at most 2^24. Consequently NumPy int64 operations cannot overflow in an admitted circuit. Coefficient conversion is checked for equality with the original stored F32 values. The verifier uses neither the decimal string's ideal rational value nor a relaxed approximation to the stored coefficient.

For the fixed until property, a success state has exact value one and a state violating the precondition before success has exact value zero. Deadlock before success also has value zero. Every positive-probability successor is enumerated. DROP is the only probabilistic branch, and every such successor increases jobs_done. Any directed cycle must therefore lie within one job count. The induced policy has exactly one successor at that count, so such a cycle has no escaping probability mass. Its least reachability fixed point is zero. Once these cycles are assigned zero, finite acyclic evaluation with exact branch fractions gives the probability at the original initial state.

This argument is specific to the parsed source and to ordinary binary32 arithmetic. A probabilistic cycle with a possible exit is deliberately rejected by the implementation, because assigning zero on first re-encounter would be unsound there. A general Markov-chain verifier would instead need an SCC decomposition and an exact or certified linear-system solve. No such generality, model-class completeness, numerical Storm equivalence for arbitrary models, or fresh generalization claim is made here.
