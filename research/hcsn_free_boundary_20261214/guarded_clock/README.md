# Guarded common clock: a conditional interior-invariance result

## Result

The added inward feedback closes the specific clock-starvation mechanism caused
by a margin approaching the outer chart boundary. Under the inherited field
bounds, parameter guard, and initial-state assumptions, the modified real-valued
system stays in an inner margin interval and has a uniform per-cell clock floor
of approximately **0.20833333333333334**. The modification changes the neural
dynamics; it is an additional design assumption, not a consequence of the
financial value-matching conditions.

The frozen two-cell numerical comparison agrees with this conclusion. In the
100-time-unit original run, the second cell's sampled minimum clock was
`5.2920630840465745e-15`. With the guard, its sampled minimum was
`0.36861285778118275`, and both cells stayed inside the prescribed inner
interval. All four DOP853 runs, the exact rational checks, short RK4 gradient
checks, active-collar derivative check, and five unit tests passed.

**This does not establish persistent spiking, nonvanishing long-horizon
gradients, successful learning, or a training-time or energy advantage.** The
guard acted during about 91% of the second cell's sampled times in the long
run, so it materially changed the orbit. Its effect is not limited to rare
floating-point emergencies.

## Definition and exact conditional argument

The inherited model uses margin \(x_i=a_i-b_i(z_i)\), recovery \(h_i\),
adaptation \(z_i\), and the per-cell common clock

\[
 q(x)={(x-L)(U-x)\over -LU},\qquad L=-1,\quad U=0.3.
\]

Write the original absolute, recovery, and adaptation fields as
\(f_{a,i},g_{h,i},f_{z,i}\). All three absolute state derivatives are
multiplied by the same \(q(x_i)\) within a cell. The original relative field
before that multiplication is
\(r_i=f_{a,i}-b_{z,i}f_{z,i}\). Parameters are fixed during each forward
trajectory. The admitted coupling is the parent's one- or two-cell field:
\(u_1=0\), \(u_2=w b_1/0.001\), with its full declared parameter guard.

The parent exact-inequality artifact bounds

\[
 |r_i|\leq B=6.730985487479667\ldots
\]

on its declared approximate field, parameter guard, and comparison intervals.
`proof.py` reconstructs the bound using exact `Fraction` arithmetic and checks
the identity

\[
 B={\texttt{xi\_dot\_abs\_max}\over\texttt{coordinate\_factor}}
   =\texttt{raw\_adot\_abs\_max}
    +\texttt{boundary\_z\_abs\_max}\,
      \texttt{raw\_zdot\_abs\_max}.
\]

The hashes of the parent field, coefficient table, bounded clock, protocol, and
invariance artifact are checked. This review inherits the parent certificate's
upstream Chebyshev field bounds; it does not independently rederive them. The
exact inequalities interpret stored binary64 constants as exact rational real
numbers. Decimal values in this document are displays, not substituted inputs
to the proof.

For \(m=0.05\), \(K=8\), define the C1 function

\[
 S(t)=\begin{cases}
 0,&t\leq0,\\
 3t^2-2t^3,&0<t<1,\\
 1,&t\geq1,
 \end{cases}
\]

and the additional absolute force

\[
 u_g(x)=K\left[
 S\!\left({L+2m-x\over m}\right)
 -S\!\left({x-(U-2m)\over m}\right)\right].
\]

The field is identically unchanged for \(x\in[L+2m,U-2m]\), approximately
`[-0.9, 0.2]`. States are never clipped. The guard is part of every RHS
evaluation; there is no path that disables it when its collars are reached.
The new dynamics are

\[
 \dot a_i=q_i(f_{a,i}+u_g(x_i)),\quad
 \dot h_i=q_i g_{h,i},\quad \dot z_i=q_i f_{z,i},
\]

so

\[
 \dot x_i=q_i(r_i+u_g(x_i)).
\]

At \(x=L+m\), the lower switch equals one and the upper switch equals zero.
Thus \(r+u_g\geq K-B>0\). At \(x=U-m\),
\(r+u_g\leq B-K<0\). Since \(0<m<(U-L)/4\), the collars do not overlap.
The inherited recovery and adaptation comparison arguments are unchanged:
their fields are unchanged and their clocks remain nonnegative. In particular,
the parent bounds \(0\leq h_i\leq1.62\) and \(|z_i|\leq2\) continue to
hold for the admitted initial values while margins remain in the outer
interval. A simultaneous first-exit argument therefore makes the smaller
product domain invariant. Local C1 regularity and these bounds give forward
continuation for the stated finite-dimensional system.

On \([L+m,U-m]\), the concave clock attains its minimum at the endpoints:

\[
 q(x)\geq q_*={m(U-L-m)\over -LU}
 =0.20833333333333334\ldots >0.
\]

The exact rational certificate also gives:

| Quantity | Approximate display |
|---|---:|
| Inner interval | `[-0.95, 0.25]` |
| Force dominance gap \(K-B\) | 1.2690145125203334 |
| Inward relative velocity at either inner endpoint | at least 0.26437802344173617 in the inward direction |
| Absolute coordinate-rate bound | 63.834270445745226 |

The exact upper endpoint for the stored constants is
\((2^{54}-1)/2^{56}\), slightly below the binary64 number `0.25`.
Consequently the initial-state gate uses exact fractions and rejects an initial
margin of exactly binary64 `0.25`. It does not round a tiny violation into a
proof of eligibility. The declared experiment's initials are well inside.

For \(\xi=\log((x-L)/(U-x))\),
\(dx/d\xi=q/\texttt{coordinate\_factor}\). Hence the implementation adds
exactly `coordinate_rate * guard(x)` to the coordinate RHS and leaves the
recovery and adaptation entries unchanged. Tests check this placement in both
coordinate and absolute representations. Real-branch selection of the C1
polynomial supplies local complex-step derivatives; complex values are probes,
not admitted physical trajectories. The joins are C1, not C2.

The per-cell intrinsic time satisfies
\(\int_0^t q(x_i(s))\,ds\geq q_*t\). This is the precise sense in which
the clock cannot starve. State velocities can still converge to zero, and
variational dynamics can still contract. Neither an equilibrium nor vanishing
gradients are excluded by a positive clock.

## Frozen finite experiment

`protocol.json` was written before proof execution, unit tests, or integration.
Its SHA-256 is
`a63e0f481ecc30a46ac276806aeba5be19e867ff88bb3ab06a7dbff4773b6e14`.
The existing initial margins, recovery, and adaptation were retained:
`[0.018, 0, 0.3, -0.012, 0, -0.2]`, with
`theta=[0.2, 0.7, 0.0004]`. Every run restarted at this same initial condition.
The integration order was original T=20, guarded T=20, guarded T=100, original
T=100. There was no tuning after viewing trajectories.

All runs used DOP853 with `rtol=1e-10`, `atol=1e-12`, `max_step=0.05`, and a
hard ceiling of 100,000 RHS calls per integration. Diagnostics were recorded
every 0.05 time units. These are numerical ODE durations, not hours. The whole
finite validation completed in about 35.9 seconds on the local CPU.

| Field and duration | Minimum sampled q, cell 1 | Minimum sampled q, cell 2 | Guard-active fraction, cell 1 / cell 2 | Solver wall time | RHS calls |
|---|---:|---:|---:|---:|---:|
| Original, T=20 | 0.2464067572 | 5.292063084e-15 | 0 / 0 | 2.444 s | 6,176 |
| Guarded, T=20 | 0.3875429757 | 0.3686128578 | 0.0723 / 0.7207 | 3.121 s | 6,875 |
| Original, T=100 | 0.005301387164 | 5.292063084e-15 | 0 / 0 | 13.965 s | 30,251 |
| Guarded, T=100 | 0.3875429757 | 0.3686128578 | 0.4623 / 0.9075 | 15.759 s | 31,274 |

Observed margin ranges over T=100 were:

| Field | Cell 1 | Cell 2 |
|---|---|---|
| Original | `[-0.7720573997, 0.2987754495]` | `[-0.9999999999999988, 0.29999999999999466]` |
| Guarded | `[-0.7720573997, 0.2033869417]` | `[-0.9084945324, 0.2059390227]` |

![Retained two-cell margin and clock diagnostics](diagnostics.png)

The corresponding sampled trapezoidal intrinsic-time estimates were
`[22.3997, 9.4596]` for the original and `[57.2877, 43.3350]` for the guarded
field at T=100. This agrees with increased clock progress; it is not a
training-speed measurement.

At T=20, final relative margin velocities were approximately
`[0.0179678, 7.49e-16]` for the original and `[-4.68e-5, 0.161898]` for the
guarded field. At T=100, they were `[1.61e-5, 3.76e-15]` and
`[-0.00345106, -0.000101485]`, respectively. Full six-dimensional absolute
velocities are retained in `RESULTS.json`; the guarded T=100 maximum absolute
velocity component was `0.00702474`. No asymptotic lower velocity bound follows.

### Threshold observations

The frozen event sections were \(x=0\) and \(x=0.05\), with both directions
recorded for each cell. Over T=100, both fields had two detected zero-margin
crossings for cell 1 (one downward, one upward), three for cell 2 (up, down,
up), and one upward crossing of 0.05 per cell. The guard moved the second
cell's later upward crossing of 0.05 from approximately `54.06765` to
`22.87156`. The first cell crossed this section at approximately `16.89340`
in both fields.

These are finite threshold crossings. One upward 0.05 crossing per cell over
this interval does not establish a recurring spike train or a limit cycle.
Event detection is numerical and is not a proof that no other root could be
missed between solver steps.

### Discretization and differentiation checks

The frozen short check used T=0.24 and 12 RK4 steps. Original and guarded
short trajectories were identical because the guard was inactive there. Their
maximum absolute-state discrepancy from DOP853 was `3.7843e-10`. The terminal
loss's three parameter derivatives from stepwise tangent propagation agreed
with a whole-trajectory complex-step calculation to `6.67e-16` and with
central finite differences to `2.00e-8`.

To avoid treating this inactive-guard check as validation of the changed
derivative, a separate frozen local probe activated both collars at margins
`[-0.925, 0.225]`. Its full 6-by-9 state/parameter Jacobian agreed with real
central differences to a maximum absolute error of `8.1743e-8`, within the
unchanged mixed tolerance. The five unit tests additionally checked the C1
glue, interior guard inactivity, force placement, initial-state rejection, and
exact source/bound identities. No long-horizon gradient inference is made.

## Cost, limitations, and reproducibility

The guarded field took more RHS calls and more wall time in both finite
comparisons. Its purpose here is a conditional uniform clock floor, not a
measured performance gain. Timings come from one local CPU execution and are
accounting observations, without repetitions, GPU measurements, energy
measurements, data loading, or a trained task. They cannot establish hardware
or learning superiority.

The uniform floor applies to this admitted one- or two-cell field and its
parameter/initial-state assumptions. Increasing fan-in, adding external inputs,
relaxing parameter bounds, changing the coefficient table, or removing the
comparison bounds requires a new bound B and corresponding K. Parameters
changing within a forward trajectory require additional boundary-transport
terms and are outside this proof. The controller changes equilibria and
possible cycles; it does not preserve the original coupled trajectories.
The exact real-arithmetic argument is separate from all sampled numerical
observations and is not a binary64 trajectory enclosure.

Files:

- `guarded_clock.py`: changed C1 field, retaining the existing bounded clock.
- `proof.py` and `proof.json`: exact rational bound derivation and assumptions.
- `protocol.json`: frozen source hashes, solver limits, initial condition,
  derivative checks, acceptance rule, and nonclaims.
- `validate.py` and `RESULTS.json`: finite comparisons, crossing times, final
  velocities, derivative diagnostics, and cost accounting.
- `raw_trajectories.json.gz`: losslessly compressed retained output times,
  six-dimensional states, margins, clocks, and guard values for all four runs.
  `MANIFEST.json` records both the compressed and decoded identities.
- `test_guarded_clock.py`: five meaningful implementation checks.
- `plot.py` and `diagnostics.png`: a figure made only from retained samples,
  with no additional integration.
- `INDEPENDENT_REVIEW.md` and `independent_math.json`: an independent review
  of the complete product-box argument and 11 exact rational checks.

For the existing plot, decode the stored trajectory with
`gzip -dk raw_trajectories.json.gz`, then run `python plot.py`. The decoded
SHA-256 is `3f6eba03ab79939d64249166766c041a04697a57d5dc268ba220e77281df2ebe`.

From this directory, tests can be rerun with
`python -m unittest test_guarded_clock.py`. For an exact protocol rerun, copy
the directory with its parent dependencies to a fresh work area, remove only
the copied `proof.json`, `RESULTS.json`, and `raw_trajectories.json`, then run
`python proof.py` followed by `python validate.py`. The runners refuse to
overwrite observations. Preserve the originals and keep all code/protocol
hashes unchanged.
