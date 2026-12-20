# HIA bounded driven temporal block, version 1

This is a fixed PRED inference primitive, not a learned PRED model. HIA computes
the complete time-dependent state transition. Python constructs the HIA source,
passes raw quantized inputs, verifies results, and manages checkpoints. There is
no host-supplied transition matrix, exponential, sine, gradient, or next state.
The native target qualified here is Linux x86_64 only.

## State equation and numerical method

For each independent two-coordinate block, let

\[
F=-\lambda I+\omega J,\quad J=\begin{pmatrix}0&-1\\1&0\end{pmatrix},
\qquad \dot h=Fh+v.
\]

Each call applies **backward Euler**, with the supplied coefficients and drive
held constant within that step:

\[
\widetilde h=(I-\delta F)^{-1}(h+\delta v),\qquad
h^+=Q_{24}(\widetilde h).
\]

`Q24` rounds each coordinate to the nearest multiple of `2^-24`, breaking exact
half ties toward positive infinity. There is no projection or clipping.
Backward Euler is not the exact continuous-time flow and does not have its
semigroup property. Subdividing a gap generally changes the numerical answer.

## Closed ABI

HIA entry `f0(readbuf source, mutbuf output, mutbuf workspace) -> u32` uses the
six-word native wrapper `(source_ptr, source_len, output_ptr, output_len,
workspace_ptr, workspace_len)`. It returns `8*n` on success or `0xffffffff`
on invalid input. The native wrapper exposes the zero-extended result word.
The caller owns stable, valid, pairwise-disjoint memory ranges for the call.
This profile does not claim aliasing support or asynchronous mutation safety.

All encodings are little-endian, densely packed without padding:

| Buffer | Exact format | Constraints |
| --- | --- | --- |
| source | `n` records `<ii Hx, Hy>` | `S=2^24`; `Hx^2+Hy^2 <= (8*S)^2` |
| output | `n` records `<ii Hx_next, Hy_next>` | exactly `8*n` bytes |
| workspace header | `<QQ T, n>` | `0 <= T <= 512`; `1 <= n <= 512` |
| workspace body | `n` records `<Hhhh L, O, Ux, Uy>` | ranges below |

`source_len = output_len = 8*n`; `workspace_len = 16+8*n`. Thus the largest
source/output is 4096 bytes and largest workspace is 4112 bytes. The external
workspace is an immutable parameter input despite its mutable ABI type.

The meanings and exact supported ranges are:

- `h = (Hx,Hy)/S`, Euclidean norm at most 8.
- `delta = T/256`, from 0 through 2; the smallest positive time is `1/256`.
- `lambda = L/256`, `64 <= L <= 512`, hence `1/4 <= lambda <= 2`.
- `omega = O/256`, `-768 <= O <= 768`, hence `|omega| <= 3`.
- `v = (Ux,Uy)/4096`, with each signed coordinate in `[-4096,4096]`.

Header availability, header ranges, exact sizes, all scalar ranges, and all
state norms are checked before the first output store. On rejection every byte
of every buffer is unchanged. Scalar state bounds precede squaring; arbitrary
rejected signed32 encodings therefore cannot overflow the norm calculation.
`T=0` still validates all fields and returns the original state bytes exactly.

## Native integer formula and overflow proof

For one block HIA computes, using checked signed64 arithmetic,

\[
R_x=H_x+16TU_x,\quad R_y=H_y+16TU_y,\quad
a=65536+LT,\quad b=OT,\quad D=a^2+b^2,
\]

\[
N_x=65536(aR_x-bR_y),\qquad N_y=65536(bR_x+aR_y),\qquad
H_j^+=\left\lfloor\frac{N_j+\lfloor D/2\rfloor}{D}\right\rfloor.
\]

This is exactly nearest rounding of the real backward-Euler result on the
specified input grids. For odd `D` an exact half-integer quotient is impossible,
so `floor(D/2)` gives the same rounding rule. HIA division truncates toward zero;
the implementation subtracts one from its quotient when the signed remainder
is negative, implementing mathematical floor also for negative numerators.

All intermediate signed64 limits follow from the admitted ranges:

| Quantity | Inclusive bound before the next operation |
| --- | --- |
| decoded state component | signed32, safely negatable in signed64 |
| admitted `abs(Hx)`, `abs(Hy)` | `8*S = 2^27` |
| state squared-norm sum, after component checks | `2^55` before checking `<=2^54` |
| `abs(Rx)`, `abs(Ry)` | `10*S` |
| `a`, `abs(b)` | `5*2^16`, `6*2^16` |
| `D` | `2^32 <= D <= 61*2^32 < 2^38` |
| `abs(a*Rj)`, `abs(b*Rj)` | `50*2^40`, `60*2^40` |
| pre-scaled numerator | `110*2^40 < 2^47` |
| `abs(Nj)` | `110*2^56 < 128*2^56 = 2^63` |
| `abs(Nj + floor(D/2))` | `110*2^56 + 61*2^31 < 2^63` |
| conservative rounded magnitude | at most `110*S+1 < 2^31` |

In fact the invariance proof below gives the much tighter output norm bound 8.
Division has a strictly positive denominator and cannot encounter signed-minimum
divided by minus one. Index arithmetic happens after `n` is bounded by 512;
all byte offsets are within the exact validated lengths. Bit packing uses
explicit wrap casts and stores only the low four bytes of each signed result.

## Real boundedness and quantization error

The inverse has Euclidean operator norm

\[
q=\frac1{\sqrt{(1+\lambda\delta)^2+(\omega\delta)^2}}
\le\frac1{1+\lambda\delta}.
\]

Thus `||h_tilde|| <= q*(||h||+delta*||v||)`. Since `||v|| <= sqrt(2) < 3/2`,
an admitted state satisfies

\[
\|\widetilde h\|\le\frac{8+(3/2)\delta}{1+\delta/4}.
\]

For positive representable `delta`, the distance of this bound below 8 is
at least `2/1025`. Each coordinate rounding error is at most `1/(2*S)`,
and the vector rounding norm is `<=sqrt(2)/(2*S)<1/S`. Since `1/S<2/1025`,
every quantized positive-time output remains inside the admitted state ball.
For zero time the integer map is exactly identity and adds no error.

Compared with an unrounded backward-Euler trajectory using the same quantized
parameters, times, drives and initial state, the state error obeys

\[
e_{t+1}\le q_t e_t+\epsilon_t,\qquad
\epsilon_t=\begin{cases}0&T_t=0,\\1/S&T_t>0.\end{cases}
\]

The rational upper bound `qbar=1/(1+lambda*delta)` suffices for exact verification.
For positive steps `qbar <= 1024/1025`, so from zero initial error a uniform
bound is `1025/S`, even when zero-time calls are interspersed. This bound is
conservative. It is not a bound against arbitrary unquantized physical inputs
or the exact ODE solution; ingress quantization and time-discretization errors
are separate. The qualification reports those distinctions explicitly.

## Build, checkpoints, and scope

The builder accepts `--compiler-root`, `--bootstrap`, and a fresh `--output`
directory. It requires pinned compiler revision
`ef784f65c50bcc3c72ffffbb715caadcf0f96b44` and the existing B3 image hash. B3
produces the machine object; the system linker links that object. No alternate
compiler repairs or substitutes for its output. Every build attempt records
source snapshots, arguments, native compiler receipt, and link result.

`NativeTemporal(build, trace_path=None).step(states, ticks, parameters)` is an
optional packing/calling helper. Native state has no hidden process history.
A checkpoint consists of the Q24 state plus the caller's cursor, clock ticks,
parameter/input suffix and their identities. The caller manages the clock;
the HIA kernel computes each `T`-dependent transition. Cold process continuation
must match all subsequent native states and clocks, not merely a final norm.

Reviewable stages: A is the kernel generator, builder, raw caller and this
contract; B is independent exact one-step and rejection qualification; C is
trajectory, ODE-discretization and cold-process qualification. Each complex
implementation stage remains below 500 source lines; generated HIA is mechanical.
This closes a finite native temporal-transition capability, not parameter
learning, automatic differentiation, general PRED competence, continuous-time
exactness, an HIA-only system, Rust product deployment, or RSI.
