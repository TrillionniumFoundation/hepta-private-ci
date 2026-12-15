# Conditional sufficient-descent check for a Q24 coupled update

This is a mathematical specification, not a claim that this package has executed.
Let Q=2^24. Use the previously frozen two-cell smooth recurrence with fixed shared
theta, exogenous inputs x, zero initial h and S, and target r. Each theta, x and r
coordinate has absolute value at most one. The fixed matrix is

\[
A=\begin{pmatrix}1/2&3/8\\-3/8&1/2\end{pmatrix},\quad
h_{t+1}=Ah_t+\operatorname{diag}(\theta)x_t,\quad
S_{t+1}=AS_t+\operatorname{diag}(x_t).
\]

Write y=h[T,1], s=S[T,1,:], e=y-r and L=e^2/2. Then g=e*s. The native S is a
fixed-point approximation of this smooth sensitivity, not a derivative of a
rounded discrete program. Arbitrary bounded buffer contents do not establish
that h and S belong to this trajectory. That association is a caller precondition.

For example, at T=1, x=(0,1), theta=(0,1/2), r=0, the true y=1/2 and s=(0,1).
If a caller instead supplies s=(0,-1), all numeric ranges remain valid and the
arithmetic candidate passes D<0, but theta2 becomes 5/8 and the true loss rises
from 1/8 to 25/128. Here D=-Q^2/16+621Q/8<0. This is an analytic counterexample
to treating a range check as trajectory validation, not an additional executed
development case. The result is an arithmetic candidate; adoption still requires
a correctly bound model, trajectory and sensitivity state.

## Gradient error

The previous recurrence gives coordinate error E_t <= 4*(1-(7/8)^t)/Q < 4/Q.
With |e|<=9 and |s_i|<=8, one RNE after the full gradient product gives

\[
|\hat g_i-g_i|\le17E_t+E_t^2+1/(2Q)
\le68.5/Q+16/Q^2<69/Q.
\]

The last strict inequality uses Q=2^24. Input quantization error, changing theta
within a trajectory, and incorrect initial/derivative states are not absorbed.

## Actual candidate step and smooth loss

Let gq be the RNE Q24 gradient integer. Define the actual integer step dq by
`dq_i = -RNE(gq_i/4)` and proposed theta by `thetaq+dq`. Reject adoption outside
[-Q,Q]^2; there is no projection. A zero step is NoUpdate.

Since A^T A=(25/64)I and ||diag(x)||_2<=1, ||s||_2<=8/3. The smooth Hessian is
s*s^T, with operator norm at most 64/9. Consequently, for d=dq/Q,

\[
\Delta L\le\hat g^T d+(69/Q)\|d\|_1+(32/9)\|d\|_2^2.
\]

Multiplication by 9Q^2 yields the integer sufficient-descent check

\[
D=9\sum_i gq_i dq_i+621\sum_i|dq_i|+32\sum_i dq_i^2<0.
\]

Acceptance requires both the parameter-box check and strict D<0. D>=0 means
that this sufficient condition is unavailable, not that all learning is
impossible. The guarantee concerns smooth L. It does not guarantee descent of
the rounded native forward computation, whose loss is measured separately.

## Integer bounds and rounding

All products and additions use checked signed i64 arithmetic. The parameter box
is checked before evaluating D, making |dq_i|<=2Q for that calculation.

| Quantity | Absolute upper bound |
| --- | --- |
| eq = native_yq - targetq | 9Q |
| sensitivity entry | 8Q |
| full Q48 gradient product | 72Q^2 < 2^55 |
| gq | 72Q < 2^31 |
| step-rounding Q48 product gq*(Q/4) | 18Q^2 < 2^53 |
| raw proposed step before box check | 18Q |
| raw proposed theta before box check | 19Q |
| squared error eq^2 | 81Q^2 < 2^55 |
| absolute sum of all D terms, after box check | 2848Q^2+2484Q < 2^60 |

The last row follows from 2592Q^2 for the gradient dot term, 2484Q for the L1
term, and 256Q^2 for the squared-step term. It needs no cancellation argument.
No admitted arithmetic reaches INT64_MIN. Negative RNE uses magnitude, ties
to even, then restores the sign. The gradient and step reuse the frozen Q48
rounding helper. Loss display uses one RNE with divisor 2Q, without an earlier
integer division by two.

## Three different loss quantities

- Smooth reference loss: `(exact_y-r)^2/2`, from the frozen Fraction recurrence.
- Exact loss of rounded forward: `eq^2/(2Q^2)`, reconstructable from the native
  squared-error numerator.
- Q24 display value: `RNE(eq^2/(2Q))/Q`; its display error is at most 1/(2Q).

Display equality does not imply equal exact losses. Accepted candidates are
re-evaluated from zero through the unchanged native recurrence. Rounded loss
increases and ties remain reported; they do not retroactively alter admission.
