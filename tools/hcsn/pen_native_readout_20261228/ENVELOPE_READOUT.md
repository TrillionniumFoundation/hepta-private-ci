# Offline envelope for a grouped linear readout

This is an optional numerical comparison. It has no loader, training dataset, network, credentials, policy override, deployment or activation path. It accepts supplied arrays and cannot establish their identity. Any refusal, numerical exception, unresolved comparison, missing group or unverified native output means retain the parent.

## Inputs

Use Python 3.11+ and NumPy. Run `python3 -BO -m unittest test_envelope_readout` here. The tests also support package-relative execution.

- Provide a finite binary32 feature matrix (rows, features) and native score matrix (rows, classes), integer labels, a fixed integer group ID for every row and all group IDs from zero through the declared count minus one. Labels index the columns in original order.
- Call `propose(features, scores, labels, groups, count)` once. The returned binary64 increment has shape (features + 1, classes). Its last row is for intercepts.
- Use the actual native head codec, decode the rounded binary32 weights and classify them with `classify_change`. Signed zero differences alone do not count as numerical changes.
- Supply correctly aligned native scorer outputs to `envelope(before, after, labels, groups, count, parent, child)`. Both readouts are decoded binary32 matrices including the bias. Check the native identity, row order, unchanged feature generation and reload independently. Existing acceptance constraints still apply separately.

## Why these quadratic forms?

For score displacement d and residual R equal to the parent's softmax minus the target indicator, the cross-entropy increase is bounded above by the inner product of R and d plus one quarter the squared norm of d. The Hessian along d is a probability-weighted variance. The variance is bounded by the squared range divided by four, hence by half the squared norm. Integrate the second derivative along the segment.

Let X contain a final column of ones. The grouped forms B are the sums of these bounds with d = XD. Add one more form for the total bound plus half the squared norm of D. Normalize each form by the squared norm of the residual in its group, or the total residual energy for the added form. Zero energy causes refusal. For one group the normalized form is the squared norm of (2R + XD) divided by four times the residual energy, minus one. A negative maximum creates simultaneous strict nominal margins.

For each simplex weight vector w, minimize the weighted sum of these normalized quadratics. With normalized coefficient matrices A and positive semidefinite Hessians Q, the minimizer solves (sum w Q)D = −sum w A. The added form keeps the matrix positive definite in the interior. The minimum is a lower bound on the best maximum. Its derivative is the vector of normalized values. The negative Hessian has entries given by the inner products of individual gradients under the inverse weighted Hessian. The solver adds a log barrier and uses simplex-tangent Newton updates. Six fixed barrier levels permit at most 12 steps each and 20 line-search probes per step. Only the final direction is used.

On the nonnegative ray along this direction a maximum of finitely many quadratics attains its minimum at a stationary point, an intersection or the endpoint. The solver checks the finite list and returns a single increment, without probing the native scorer. The reported floating point primal and dual values are diagnostics. They are not rigorous global optimality certificates.

## Scope of the output check

A nominal linear displacement can differ from actual scores after coefficient conversion, dot-product rounding and bias addition. The envelope checks the supplied native score difference directly. The parent scores stay fixed. For each actual new binary32 score take the larger of the distances to its next higher and next lower finite binary32 numbers. These radii define an independent rectangular neighborhood around the candidate scores.

For each component and any extra shift h within radius e, the quadratic change is (R + d/2)h + h²/4. Its upper bound is |R + d/2| e + e²/4. Add these terms to the original grouped upper bounds and require all to be strictly negative. Their sum plus the actual squared parameter penalty must be strictly negative as well.

Conversion from binary32 is exact. Finite binary32 differences fit in 210 decimal digits. The module evaluates the exponential using Decimal, widens by adjacent values and uses directed 60-digit arithmetic for softmax, the bound, the perturbation budget and parameter penalty. Results depend on correctly implemented Decimal arithmetic. String endpoints preserve the computed bounds.

This is conditional on the supplied scores. The interval does not imply that a different backend, compiler, weight perturbation or future dataset falls inside this neighborhood. It does not certify the predicted class, establish an out-of-sample result or replace any other acceptance check.
