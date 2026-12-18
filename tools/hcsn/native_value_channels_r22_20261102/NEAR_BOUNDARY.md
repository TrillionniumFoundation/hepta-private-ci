# Native evaluation at the financial default boundary

The operator now accepts log-distance `x=log(V/B)` in `[0, 0.6]` on its existing nine-parameter profile. It still rejects negative log-distance. At `x=0`, the risk channels return **continuation-side right derivatives**. Extending their values as 1 below zero would not make those risk channels differentiable across the boundary.

This ports an existing repository stabilization idea to the native R22 process. R11 already had a tenth-order local equity evaluation and a quintic blend. The December 9 research branch also contains newer scalar high-precision pricing work. This change is an engineering extension of the main-branch Rust operator, not a claim of a new mathematical model or the most advanced research branch.

## Derivation and implementation

The financial source is He and Xiong, *Rollover Risk and Credit Risk*, Journal of Finance 67(2), 391–430 (2012), [author-hosted final paper](https://zhiguohe.net/wp-content/uploads/2023/12/The-Journal-of-Finance-2012-HE-Rollover-Risk-and-Credit-Risk.pdf). In log-distance, its equity equation (11) becomes

\[
\tfrac12\sigma^2 E_{xx}+a\sigma^2 E_x-rE+n(x)=0,\qquad E(0)=E_x(0)=0,
\]

where `a=(r-delta-sigma^2/2)/sigma^2` and `n(x)=delta*B*exp(x)-(1-tax)*C+d(B*exp(x),m)-P/m`. Differentiating this ODE gives

\[
E^{(j+2)}(0)=\frac{2r}{\sigma^2}E^{(j)}(0)
-2aE^{(j+1)}(0)-\frac2{\sigma^2}n^{(j)}(0).
\]

The implementation evaluates the tenth-order polynomial by Horner's method, retaining all ten forward derivatives. It obtains derivatives of `T(x)=exp(k*x)*Phi(A-x/s)` from `T'=k*T-U/s` and `U'=(k+A/s-x/s^2)*U`, where `U=exp(k*x)*phi(A-x/s)`. This avoids high-order binomial sums. A quintic weight joins the local series to the existing A7 evaluator; the weight and its first two derivatives match at both ends. On the registered box, the pure series covers `x<=0.0025` and the blend ends at `0.005`. Existing inputs `x>=0.005` still use the same A7 arithmetic.

The original R11 transition upper limit `0.002` left measurable cancellation in tiny equity price perturbations: the native Jacobian agreed with high-precision differentiation, but ordinary central differences at step `1e-7` failed the unchanged autograd acceptance checks at `x=0.0015` and `0.003`. Extending the numerical series interval repairs that loss of forward accuracy without changing the financial equation or relaxing derivative tolerances. Throughout the enlarged interval, `x/(sigma*sqrt(m))<0.048` in the registered box. This scale check motivates the local expansion; independent high-precision checks, rather than that inequality alone, qualify its numerical errors.

For an independent check, let `z=sqrt(a^2+2r/sigma^2)`, `gamma=a+z`. The zero-initial-data Green solution is

\[
E(x)=-\frac1{z\sigma^2}\int_0^x
e^{-\gamma(x-t)}\operatorname{expm1}(2z(x-t))n(t)\,dt.
\]

`verify_near_boundary.py` evaluates this integral with 60-digit mpmath arithmetic, uses complex-step parameter/state derivatives, and checks an ODE residual built from the native state tangent. It does not call R11 or reuse the native Taylor recurrence.

## Reproduction and limits

```sh
rustc --edition=2024 -O tools/hcsn/native_value_channels_r22_20261102/main.rs -o /tmp/hcsn-value-channels
python tools/hcsn/native_value_channels_r22_20261102/verify_near_boundary.py --binary /tmp/hcsn-value-channels
```

The default check covers boundary matching/pasting, both blend joins, tiny positive distances down to `1e-12`, eleven ODE-residual locations, and rejection below zero. `--box-grid` adds all 512 physical-box corners at the series endpoint, blend midpoint and old-domain endpoint, plus complete Jacobians at 32 representative corners. `--prior-binary` checks exact equality of values and Jacobians on the previously admitted domain. Row counts and measured errors are written to the result, rather than treated as a uniform error proof. The production operator remains scalar Linux FP64 Rust with libm, not an HIA or GPU kernel. No network accuracy, autonomous spiking, training-speed or energy claim follows from this numerical repair.
