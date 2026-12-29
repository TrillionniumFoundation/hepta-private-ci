# Independent premeasurement reverse review

The root reviewed the complete protocol, 32-block canonical layout, deterministic design generator, word-width argument and continuous reverse derivation before receiving any head-slice/full-credit measurements. The actual frozen JSON has 136 ordinary directions and 32 low-RMS directions (912 three-step comparisons); the head slice has 57 and 14 (384 comparisons). No model was evaluated in this identity/count check.

## RMS pullback

For dimension D, epsilon > 0, r^2 = ||x||^2/D + epsilon and n=x/r,

    J(x) = I/r - xx^T/(D r^3) = (I - nn^T/D)/r.

J is symmetric. Its radial eigenvalue is epsilon/r^3 and every tangential eigenvalue is 1/r. At x=0 every eigenvalue is 1/sqrt(epsilon). Thus ||J||_2 <= 1/sqrt(epsilon), and both layers must propagate

    bar_x = (bar_n - n * mean(n * bar_n))/r.

Differentiating only the numerator omits the rank-one term. Epsilon is the exact binary64 source value, so a numerical bound must respect that value.

## Complete event and state paths

In reverse event order, the hidden cotangent sums all seven head pullbacks. Each residual layer contributes its direct hidden path and out/mix/gate/drive/time paths. Later-event recurrent cotangents must be added before applying the local scalar-flow derivatives. In reverse layer order the complete upper-layer input cotangent becomes the lower-layer output cotangent in the same event.

Let a be the exact frozen binary64 residual constant, not exact 1/sqrt(2). For x_plus=x+a*(W_out*m+b_out), q=a*bar_x_plus supplies the out gradients, W_out^T*q supplies bar_m, and bar_x_plus supplies the direct residual. The previous 8320-coordinate credit simplification cannot be applied to the complete parameter set.

A reset is an exogenous flag assigning both recurrent states of both layers a parameter-independent half. All four pre-reset state cotangent blocks must become zero. An event-0 reset therefore gives zero initial-state cotangent even when the supplied initial state changes. An internal reset cuts cross-boundary state paths; earlier losses still contribute parameter gradients.

For arbitrary segmentation, the prefix needs the suffix terminal-state cotangent. Independently averaging segment gradients is generally wrong. The protocol's all-reset decomposition is valid because every cross-event state edge is cut. Its integer check must combine single-event unnormalized sums before the same final division by T.

## Numeric-domain review

The stated bounds keep intermediates below the signed i64 Q40 ceiling: RMS dot product <=2^22 real units, affine transpose sum <=2^21, and loss <=917504. The RMS numerator must be compared with 4096*r before division; guarding an already overflowing result would be insufficient.

Ambient gradients of bias coordinates with zero admission cap remain part of the mathematical derivative. Their continuous-reference finite differences do not authorize updates under the old admission profile.

This is a derivation/domain review. Actual native code, integer-reference equality, independent continuous reverse, all selected finite differences, refusals, memory preservation and measured costs remain execution gates.
