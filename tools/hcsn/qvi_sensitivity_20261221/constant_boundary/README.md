# Constant-boundary renewal oracle

This directory retains the six-grid calculation reported in
[`CONTINUUM_AND_TRAINABILITY.md`](../CONTINUUM_AND_TRAINABILITY.md), Proposition 4.
The inline exploratory calculation preceded this saved replay. Parameters and
levels were retained unchanged; this is not a preregistration claim or an
experiment on a trained moving-boundary controller.

## Analytic reference fixed before the retained replay

The arithmetic diffusion has drift `mu=-.5`, diffusion coefficient `D=.03125`,
two absorbing ends at `0,L=2`, reset gap `g=.45`, fixed refractory delay
`tau=.1`, and positive discount `q=.5`. Set

\[
\beta=\mu/(2D),\quad z=\sqrt{\beta^2+q/D},\quad
H(g)=e^{-\beta g}\frac{\sinh(z(L-g))}{\sinh(zL)}.
\]

`H` is the discounted probability of lower absorption before upper escape,
the solution of `D H''+mu H'=q H`, `H(0)=1`, `H(L)=0`. For a reset cycle,

\[
\delta=e^{-q\tau},\qquad
S(g)=\frac{H(g)}{1-\delta H(g)},\qquad
\frac{dS}{db}=\frac{-H'(g)}{(1-\delta H(g))^2},\qquad
-H'(g)=H(g)[\beta+z\coth(z(L-g))].
\]

Here `g=reset-b`, so differentiating the constant boundary changes only the
reset gap. These are analytic continuous references evaluated in float64;
the JSON retains full float64 values, not exact real arithmetic certificates.

## Discrete reference

Use `M=40*2^n`, `h=.05/2^n`, `dt=.0125/4^n`, `A=8*4^n`, for `n=0..5`.
The fixed delay is exactly `A*dt=tau`. Define

\[
r_\pm=D/h^2\pm\mu/(2h),\quad k_\partial=2D/h^2,\quad
q_h=\operatorname{expm1}(q\,dt)/dt.
\]

For the active backward generator `G_h`, solve the tridiagonal system
`(q_h I-G_h) H_h = k_boundary e_0`. Its interior diagonal is
`r_plus+r_minus+q_h`; end diagonals are `r_plus+k_boundary+q_h` and
`r_minus+k_boundary+q_h`. Upper/lower off-diagonals are `-r_plus`/`-r_minus`.
The modified discount `q_h` follows from discounting each event at its step
end, rather than substituting a continuous resolvent into the discrete chain.

Deposit at cell centers with the same cubic B3 weights used by the model.
Compute their exact derivative through `g=reset-b`, then form
`S_h=H_h(g)/(1-delta H_h(g))` and its quotient-rule boundary derivative.
The theorem predicts `O(h^2+dt)` error, with approximately fourfold error
reduction per level because `dt` scales as `h^2`.

## Replay and evidence

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 tools/hcsn/qvi_sensitivity_20261221/constant_boundary/verify.py
```

`verify.py` writes `RESULTS.json` and `TIMING.json` beside itself unless an
output directory is supplied as its sole argument. It performs exactly six
tridiagonal solves. It retains full observations, absolute errors, error ratios,
linear-system residuals, numerical invariants, input parameters, source hash,
Python/library versions, platform, and thread environment. The timing receipt
includes imports, all six solves and the result write; it explicitly excludes
the final timing-receipt write. Root's execution receipt may additionally
measure process/orchestration time.

No nonlinear controller, network training, input sensitivity, or finite-domain
to-half-line limit is tested here. The retained values support only this
constant-boundary finite-corridor observable and derivative comparison.
