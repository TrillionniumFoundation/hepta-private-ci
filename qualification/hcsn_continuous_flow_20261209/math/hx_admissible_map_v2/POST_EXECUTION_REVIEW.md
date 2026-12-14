# Independent saved-evidence review: admissible parameter map v2

## Result and what it resolves

The frozen first run passes its complete declared finite qualification:
**45 main cases, one separately declared supplemental admitted pressure
point, three expected numerical refusals, and all 4,721 scalar gates**.
The existing, unchanged float64 HX boundary entry was actually invoked at
all 46 admitted points and returned finite values in the strict harmonic
recovery domain. Its output comparisons also passed.

I independently recomputed all 4,721 saved gates, source hashes, roster
coverage, pressure dispatch, three integration layers, proof slacks and
summary maxima using the saved values and 120-digit standard-library Decimal
arithmetic. The audit imported no candidate, oracle or HX implementation and
made no new boundary call, model forward or fit. It passed on its first run.

This closes the observed **separate-float64-parameter integration defect on
the new sufficient parameter family and the declared roster**. It does not
repair v1 while preserving v1 outputs: adding the numerator floor and the
recovery margin deliberately changes the family. The original v1 result,
including its 7.9105529901% worst materialization discrepancy, and all nine
v1 source pins remain byte-identical.

## Three distinct numerical layers

| Layer | Largest observed error | Frozen gate | Evidence scope |
|---|---:|---:|---|
| New latent map value relative error | 1.510205274e-12 | 5e-10 | P, alpha, b, R against independent 80-digit new-family oracle |
| Scaled three-coordinate Jacobian error | 1.510249993e-12 | 2e-9 | C, zeta, z_alpha, fixed physical shape and epsilon |
| Relative Jacobian error where scaled reference signal is at least 1e-7 | 4.032686747e-9 | 2e-7 | Meaningful-signal gate; not a claim about every tiny derivative |
| Two directional JVP errors, scaled | 5.034280428e-13 | 2e-9 | The same exact-binary directions for candidate and oracle |
| Separately materialized P64/alpha64 into 80-digit financial N, b, R | 2.302500866e-11 | 1e-8 | Worst is R at the supplemental high-logit pressure point |
| Actual unchanged float64 HX entry, b/R relative error | 1.445670699e-12 | 1e-8 | Worst is b at base/cancellation_scale; 46 real saved invocations |

The existing-entry error being smaller than the 80-digit materialization
error on this roster does not mean that recomputing approximate moments
uniformly improves accuracy. They are different error paths. The second
layer isolates the financial formula at the returned binary parameters;
the third includes the legacy entry's own moment and floating-point errors.
Both are explicitly checked against the ideal new family.

The 64/96-node oracle derivative agreement is at worst 1.593086306e-58,
below its fixed 1e-35 consistency gate. Its largest scaled imaginary residual
is 3.098602589e-79. The audit accounts for serialization of the stored
80-digit complex components. These are consistency checks, not an
interval-enclosed error bound for the whole input domain.

## Proof-to-data consistency

The run preserves the complete C chain through
`zeta + C(u+chi)` and `zeta + C(v+chi)`, with
`chi=sqrt(1+n_C^2)/1024` and `beta=1023/1024`. The error bound uses total
parameter errors relative to this ideal new family, including moment and
arithmetic approximation; it does not classify them as final rounding alone.

The largest observed numerator amplification is
`kappa_N=598.7553007461`, below the proved upper bound 1025. Maximum total
parameter relative errors are `e_P=4.227109839e-13` and
`e_alpha=9.040295729e-13`. Every observed materialization error is below
its corresponding N/b/R bound; all saved bound-excess gates are zero.

The independently recomputed minimum sufficient slacks are:

| Condition | Minimum slack |
|---|---:|
| `1 - 1025 e_P` | 0.9999999995667212 |
| `1 - e_alpha` | 0.9999999999990960 |
| `1 - beta(1+e_alpha)` | 0.0009765624990968533 |
| `(1-e_P) - beta(1+e_R)` | 0.0009765620659964044 |

All are strictly positive, and the materialized N is positive at all 46
admitted points. The 1e-60 arithmetic slack is used only when comparing a
saved 80-digit observed error with its algebraic bound. It does not relax
the separate 1e-8 integration accuracy gates or strict-domain gates.

## Pressure behavior and retained limits

The high-logit pressure point is a predeclared supplemental acceptance in
v2, with the same full value, Jacobian, JVP, materialization and legacy-entry
checks as a main point. It is not silently counted among the original 45.
The other three declared cases retain their expected NumericalAdmissionError
refusals for sigmoid underflow, recovery underflow and output overflow.

At the admitted high-logit point, the float64 sigmoid rounds to one, leaving
one equality in a displayed intermediate strict inequality chain. This is
retained in the result. The 80-digit chain and the required final beta-margin
domain remain strict; no gate was changed to hide the intermediate equality.

Qualification covers only the finite, three-coordinate parameter paths.
Physical-shape derivatives, float32/GPU/native paths, arbitrarily close
boundary states, a full price-and-renewal composition, and task training are
outside this result. Other modules may qualify parts of those paths, but
this map result alone does not do so.

## Cost and immutable source identities

The first qualification used 5.613770512 seconds wall and 5.599788319 seconds
process CPU. Its enclosing process used 6.436207192 seconds wall. The
independent saved-evidence audit used 0.123884809 seconds internally,
0.179443460 seconds including its subprocess. These audit and qualification
costs are separate from training and do not establish a speed advantage.

| Artifact | SHA-256 |
|---|---|
| Frozen result_v2.json | c291577f3351a1fb347ae79058287fa98979daed1e726af0344a74c1cff7cf21 |
| Frozen 10-source manifest | c198361bbb306057cbf88fc46344cc7dbe341cbca9d23f4b7a7413d697949437 |
| Pre-execution review, exact copy pinned in manifest | 1fd1911e3444cc8182f200adbf983426691cfc9efa6ce0c38da8c1cebb586555 |
| audit_hx_admissible_map_v2_evidence.py | 64017f76ecb79fc500c9f514b6e09591a6e96649e13b83785eb7b9c3d31b3f52 |
| hx_admissible_map_v2_independent_audit.json | 1afa03de61a8c49e969f4e88229c7c0f2b1bcca88f5b121f3228135e98f372a8 |
| First audit-run receipt | 223034c3e38163330f2b47b4a49297b0b4985896ba85c8c5e7dc1dd6d5f11c22 |

The audit and this review are addenda. Neither changes the earlier
`AUDIT_SUMMARY.md`, its frozen source manifest, the v1 evidence, or the v2
candidate, oracle, protocol, roster and first-run result.
