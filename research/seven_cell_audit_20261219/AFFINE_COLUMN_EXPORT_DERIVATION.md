# A bounded direct-affine export with one hidden unit per output

This derivation proposes a second exporter for the existing HMCELL3 numerical
profile. It has not yet been implemented or executed. Its reference is the
exact real interpretation of fixed binary64 coefficients, not an unproved
identity with every platform's floating-point matrix multiplication.

## Construction and admitted domain

Let the direct head be `z_k = beta_k + sum_i A_ik x_i`, with declared positive
radii `R_i` and `|x_i| <= R_i`. Set `a_ik = R_i A_ik`, `u_i = x_i/R_i`, and
`Q=4096`. All choices and rounding below use exact rational arithmetic.
Use `round_plus(t)=floor(t+1/2)`, including negative half ties.

Retain the original shape limits `1<=n<=512` and `1<=b<=32`, with `h=b`.
Radii and coefficients must be finite; radii must be positive. Reject a wrong
shape or out-of-domain input before adaptation or any native call.

For each output, let `L_k=sum_i |a_ik|`. Choose the smallest
`S_k` in `{2^j : -12 <= j <= 2}` for which `S_k >= L_k`.
If `L_k>4`, this column-scaled construction is unavailable; this is an explicit
rejection, not a change to the domain or silent coefficient clipping.
The zero column uses `S_k=1/Q`.

Take hidden width `h=b` and set

\[
 W_{ik}=\operatorname{round}_{+}(Q a_{ik}/S_k),\quad B_k=0,
 \qquad V_{jk}=Q S_k\,\mathbf1_{j=k},\quad
 C_k=\operatorname{round}_{+}(Q\beta_k).
\]

Reject a bias whose rounded value is outside signed int16. Since
`|a_ik|<=S_k`, every W lies in `[-Q,Q]`; every diagonal V is an integer in
`[1,16384]`. Off-diagonal V and hidden biases are zero. Thus both weight
matrices fit the admitted int16 representation without saturation.

Every first-layer dot prefix has absolute value at most `n*Q^2<=2^33`.
For each output the diagonal second-layer prefix is at most `4*Q^2=2^26`;
including the bias term gives at most `3*2^26`. Hidden rounding adds only
`Q/2`. These bounds remain safely inside the existing signed-i64 arithmetic
and positive `2^40` offset used by the unchanged native kernels.

Use the same exact bounded input adapter as the identity-hidden construction:
`F_i=round_plus(Q x_i/R_i)` and `q24_i=Q F_i`. Its domain check precedes
quantization. Conversion of q24 back to Q12 is exact, and `|F_i|<=Q`.
The artifact does not serialize R, so the adapter/domain identity must remain
bound to the artifact in the host's input profile.

## Uniform raw-logit error

The reference preactivation `t_k=sum_i u_i a_ik/S_k` has `|t_k|<=1`.
The native preactivation before hidden rounding is
`tq_k=sum_i (F_i/Q)(W_ik/Q)`. Therefore

\[
 |t_k-t^q_k|\le
 \sum_i|a_{ik}/S_k-W_{ik}/Q|
 +\frac{\sum_i|W_{ik}|}{2Q^2}.
\]

Native rounding contributes at most `1/(2Q)`. Since clipping is 1-Lipschitz
and `clip(t_k)=t_k`, the same sum plus `1/(2Q)` bounds
`|t_k-H_k/Q|` even if quantized `tq_k` crosses a clip boundary.
The diagonal second layer is exact: its raw output divided by Q squared is
`C_k/Q + S_k H_k/Q`. Consequently the uniform bound is

\[
 E^{\rm column}_k=
 |\beta_k-C_k/Q|+
 S_k\left(\sum_i|a_{ik}/S_k-W_{ik}/Q|
 +\frac{\sum_i|W_{ik}|}{2Q^2}+\frac1{2Q}\right).
\]

There is no second-layer rounding term because V is represented exactly and
the final integer dot product is read in Q24 units. The expression is a bound,
not a claim that its summands are simultaneously attained.

When the target and native output both use the owner's [-8,8] clip, a valid
per-coordinate bound is `min(E_column,16)`. For a claim about the original raw
affine target through that owner, the sufficient condition
`|beta_k|+L_k+E_column_k<=8` ensures neither side is clipped. Failure of this
condition does not prove clipping occurs; it leaves raw-target compatibility
unestablished. Binary scalar NLL, two-logit softmax NLL and zero-one decisions
must retain their respective Lipschitz or margin conditions.

## Cost and the next functional comparison

The unmodified dense MEM kernels execute `n*b+b*b` multiply-accumulates per
input for this layout, excluding bias additions, rounding, serialization and
host work. The identity-hidden layout executes `n*n+n*b`; the original direct
affine head executes `n*b`. For the fixed 11-input, 2-output research head,
these are respectively 26, 143 and 22. Sparse zeros do not eliminate executed
dense operations in the existing kernels.

Lower arithmetic cost does not imply smaller error. Compare the two exact
artifact-specific E vectors, actual output values, retained bytes and measured
call cost on the same frozen inputs. A future implementation must first fix
its accepted domain, source/bias/scales, native image and rejection behavior;
then validate through the actual three HIA objects. Such a functional comparison
does not evaluate learning quality, unbounded Gaussian/Laplace input support,
ordinary-owner admission or recursive self-improvement.

Source contracts: the direct branch of [LocalHead at the frozen scientific source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/423817d64e5f07251c0dc9d9bf4f0b75506e46af/scripts/hepta_cells/semantic.py),
and the [fixed MEM numerical/ABI qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d0f4e4852580f7a810ceea49a64a1a5ef25b6ec/research/seven_cell_audit_20261219/NATIVE_CORE_QUALIFICATION.md).
