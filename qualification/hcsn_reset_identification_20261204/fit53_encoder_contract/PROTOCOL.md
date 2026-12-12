# Frozen pure-parameter rank audit of actual fit53 belief retention

This protocol is sealed before forming any rank matrix, computing modular pivots, or examining singular values. It extends a read-only source audit; it does not execute a neural forward, a policy, an owner, training, new observations or blind data.

## Source and layout

Use the exact `TRAINED_MODEL.json.gz` archived at PR #8028 head `57655b024867fc861f0d7d82a2d930265c5e69ee`. Decoded JSON SHA-256 must be `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`, 384440 bytes. Full raw input and fixed-head `lib.rs`, `policy_reference.rs`, `policy.rs` are retained with hashes.

The source contract says the 85 coordinates are exactly 43 public features, 33 full mass coordinates, then 9 predictive-bank coordinates. For zero-based indices, Wm=W1[:,43:76] and Wb=W1[:,76:85]; W1 is 48x85 and b1 has length48. The hidden operation is componentwise tanh(W1 x+b1). No numerical forward will be evaluated in this audit.

The existing READ rank-7 certificate concerns a different observation interface. No result here will redefine A or replace the earlier frozen certificate. Complete checkpoint mass also must not be called the independent fixed-reference posterior: the reference evaluator explicitly keeps those laws separate.

## Predeclared algebraic questions

Let D=[I_32;-1^T] (33x32), so differences of simplex beliefs have the form D u. Build the following rational matrices directly from original binary64 weights, without a floating-point subtraction first:

1. C=[Wm D,Wb], shape48x41. Full column rank is sufficient to retain every simplex belief at a fixed public vector, even when the 9-vector bank is an arbitrary function of that belief. The real componentwise tanh is injective; equality of hidden values implies C[u-v;g(p)-g(q)]=0, hence p=q.
2. N=[Wm,Wb], shape48x42. This stronger auxiliary test removes the exact-sum-one assumption. Native raw-table mass is only checked near mass one, with explicit normalization following successful observations. If N is full column rank, the result covers arbitrary 33-component mass and arbitrary bank at a fixed public vector.

Both questions are declared in advance. For either matrix, this experiment is a sufficient-certificate test, not a mandatory scientific success gate. Failure to obtain a full-rank modular minor is **unresolved**, not a proof of rank deficiency over the rationals or actual information loss. No alternative prime will be tried.

## Fixed exact arithmetic certificate

Use the single prime p=2^31−1=2147483647. Verify its primality by the Lucas–Lehmer sequence for exponent31 in the producer; independently verify the exponent and modulus by exhaustive trial divisibility up to the integer square root in the checker. A prime proof does not depend on a probabilistic test.

Convert every binary64 weight to its exact dyadic rational numerator/denominator. Its denominator is a power of two and invertible modulo odd p. Map it to the finite field exactly. Form Wm D by subtracting these mapped entries, equivalently exact rational differences before reduction; do not subtract weights in binary64 and then map the rounded result.

Determine rank by deterministic modular elimination scanning columns left to right and taking the first nonzero available row. Preserve selected original row indices, column indices, the square pivot minor, its modular determinant, and the inverse minor when full column rank. A nonzero determinant modulo p proves the corresponding rational determinant is nonzero, since no input denominator is divisible by p. Include Wb rank as a diagnostic from the same prime.

The independent checker must reload the original gzip and derive the weight blocks without importing the producer. It must check the primality condition, input/source/protocol hashes, all matrix dimensions, the archived pivot matrix, and the proposed modular inverse by direct matrix multiplication. An additional modular determinant recomputation is allowed. It must not use floating-point rank as the certificate.

## Numerical conditioning and limits

Report binary64 singular values and condition numbers of C and N, plus any exact-to-binary64 assembly difference, as diagnostics only. Singular values do not prove exact rank and do not establish a uniform inverse bound after tanh. No hidden preactivation, tanh, sigmoid, loss, policy score, sample or trajectory is evaluated.

The conclusion, if certified, is restricted to fixed known public features, these fixed parameters, and ideal real arithmetic with exact tanh. It is not injectivity across different public vectors, a binary64 no-collision guarantee, a uniform non-saturation bound, linear-Q separability, task optimality, external-reference calibration, or a replacement for credit assignment/BP. A left inverse may require atanh and nonlinear downstream computation; existence does not make the current affine output head implement it.

## Reports and gates

Implementation gates: exact input/source/protocol hashes; actual85/48/4 layout and bank contract; prime proof; correct dyadic reduction; nonzero modular pivot determinant whenever full-rank certification is reported; independent inverse/determinant checks. Retain both C and N results whether certified or unresolved. Record runtimes and complete source identities. Do not mutate earlier archived observability, reset or phase artifacts.

The accompanying source report must enumerate all85 input positions, identify complete mass retention and the9 bank rows, distinguish full historical filtering from the short public history summary, and separate checkpoint-law task expectations from independent-reference expectations. The identity block already proves input-level recovery of the supplied mass; no numerical rank experiment is needed to establish that fact.
