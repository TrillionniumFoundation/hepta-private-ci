# Reflected upper boundary: independent research profile

This directory contains an **untrained research profile** and numerical
qualification tools. It replaces the old kernel's absorbing upper ledger with
a reflecting upper wall. The old `hcsn_qvi.rs` and every HCSNQ001 checkpoint
retain their original semantics. No checkpoint is decoded here; no classifier,
learned controller, training, JVP, or VJP is run by these native interfaces.

The derivation and scope are in
[`REFLECTING_UPPER_PROFILE.md`](../../../research/hcsn_audit_20261221/REFLECTING_UPPER_PROFILE.md).
`PROTOCOL.json` freezes the new profile, fixed constants, input grid, and law
qualification cases before the first native execution. `reference.py` and
`qualify.py` are the independently written analytic/FV oracle and execution
owner; they produce the evidence required before claiming numerical agreement.
Their results must not be inferred from the source alone.

The completed qualification passed 1,422 checks, followed by 27,834 independent
saved-data consistency checks. [RESULT_REPORT.md](RESULT_REPORT.md) records the
field, transition, recurrence and refinement results, the earlier compile
failure, and the limits of the retained evidence. [RAW_RESULTS.zip](RAW_RESULTS.zip)
preserves the complete successful artifact. The separately implemented
[coupled network](../reflected_network_20261221/README.md) subsequently completed
whole-network derivative qualification and a full-parameter pilot; those
operations are not counted as executions of these scalar/law interfaces.

## What changes mathematically

Use relative coordinate `y=X-b`, with `0<=y<=L=2`. Because `L` is fixed, the
absolute upper wall is `b+L`; both walls move when `b` changes. Lower hitting
starts a deterministic refractory delay, then releases mass through the old
new-boundary B3 reset. Reflection makes eventual lower hitting probability one;
`h(y)` denotes its **discounted** transform, not its eventual probability.

The analytic backward upper condition is `f_y(L)=0`. The forward condition is
`(mu-v)*p(L)-D*p_y(L)=0`, not `p_y(L)=0`. This closed marginal forward PDE applies
to prescribed deterministic boundaries, including deterministic population-law
feedback for fixed inputs. General boundaries correlated with individual
Brownian paths require conditional drift and joint reset-source information.

`reflected_ops.rs` provides `Fields::point(y)`, `Fields::phase(b)`, and
`Fields::observations(state,cell)`. The Call field has both a double zero at the
lower boundary and zero slope at the upper boundary. It is **not globally
convex**: curvature becomes negative near the upper wall. Dividing it by the
new `C_reflected(L)` changes the meaning of old learned gains. The finite-b
intercept and reset cost satisfy the stated matching equations, but the cost
is implied by `b`; this does not establish an independent optimal-stopping
solution or identify the risk channel with a vanilla financial put.

The positive risk amplitude multiplies `psi=2*h-h*h`. Remaining-age phase
values use the same discount convention as the derivation. Spatial derivatives
and the scalar `dK/db`, `dj/db` columns are analytic diagnostics; no full-network
gradient implementation is supplied by this profile.

`reflected_law_step` first requires every input escape entry to be exactly zero.
It then calls the pinned original law once, adds the newly removed top mass
back to `active[39]`, sets escape to zero, and validates the result. Interior
rates, lower events, FIFO delay, and new-frame reset are unchanged. It neither
clips probabilities nor renormalizes mass. These continuous analytic fields
are sampled on the 40-bin grid; they are not asserted to solve its discrete
boundary-value problem exactly.

## Compile and native interfaces

From the repository root, after the frozen source and independent checks have
been reviewed:

```bash
rustc --edition=2024 -O tools/hcsn/reflected_boundary_20261221/qualification.rs -o /absolute/new/output/qualification
```

The executable has no checkpoint, training data, or model parameter argument.
Its registered commands are:

```text
qualification fields
qualification constant -0.45 4096
qualification constant -0.25 4096
qualification constant -0.05 4096
qualification upper-edge -0.45
qualification upper-edge -0.25
qualification upper-edge -0.05
qualification matrix -0.45
qualification matrix -0.25
qualification matrix -0.05
qualification moving 4096
qualification reject-escape
```

These twelve commands invoke 16,531 complete eight-cell law transitions,
or 132,248 cell updates. Field evaluation and the input-escape rejection call
do not invoke the original law. The additional `phase B` interface exports the
complete active/remaining-age field arrays; it is outside this first execution
plan. General positive step counts up to 1,000,000 are accepted by the native
runner, but extra runs require their own declared record and are not part of
the registered 4,096-step qualification.

`fields` emits 55 CSV rows, with five boundaries `[-.45,-.35,-.25,-.15,-.05]`
and eleven positions `[0,1e-12,1e-8,.005,.025,.25,.45,.65,1,1.975,2]`.
The exact header is:

```text
b,y,call,call_dy,call_dyy,hit,hit_dy,hit_dyy,one_minus_hit,risk_shape,risk_shape_dy,risk_shape_dyy,intercept,reset_cost,amplitude,mfpt_reset,event_rate,reset_cost_db,event_rate_db,call_scale
```

`matrix B` emits `source,target,probability,lower_event,returned_upper`, with
48 basis columns and 48 destinations per column. Indices 0–39 are active bins;
40–47 are remaining-age bins. Event and returned-upper entries repeat within
each source column as metadata. Every column uses one complete eight-cell law
call, with identical basis states in all cells. The independent oracle must
check the entire matrix, not only column sums.

The three law modes emit JSON with these keys:

```text
schema, profile, status, mode, steps, completed_steps, law_attempts,
law_successes, dt, initial_boundary, final_boundary, active[40], age[8],
escape, event_count, returned_upper_total, last_events, last_returned_upper,
tail_steps, tail_events, tail_rate, maximum_mass_error, minimum_probability,
maximum_abs_velocity, maximum_escape, max_cell_disagreement,
b3_interval_changes, observation_call, observation_risk, elapsed_seconds
```

The full final state and event totals describe cell 0. Mass, positivity, escape,
and cell-disagreement extrema inspect all eight cells throughout the run.
`tail_steps=min(1024,steps)` and `tail_rate=tail_events/(tail_steps*DT)`.
Constant/moving runs start from B3 reset mass; upper-edge runs start with unit
mass in the last active bin. The prescribed moving boundary is
`b_n=-.25+.15*sin(2*pi*n/512)` and velocity is `(b_n-current_b)/DT`; no controller
or threshold is fitted. `b3_interval_changes` counts changes of reset spline
interval across consecutive frames.

`reject-escape` constructs a valid old-law state with `escape=1`, no active or
age mass, and `b=-.25`. Success is a JSON rejection receipt with
`status="rejected"`, `reason="NonzeroEscape"`, `state_unchanged=true`, and zero
original-kernel attempts/successes. This prevents silent reuse of an absorbing
state as a reflected state.

Native `elapsed_seconds` ends before stdout serialization. The owner must
retain complete process wall/CPU times, source and executable identities,
stdout/stderr/return codes, reference calculations, and artifact costs. A law
failure emits a partial counter receipt and exits unsuccessfully. A failed or
incomplete run is retained; unreturned counts are not silently treated as zero.

## Numerical qualifications and limits

Near zero, Call evaluation removes its first-order term analytically and uses
a 24-term exponential remainder for small arguments. Call slope uses separate
lower- and upper-endpoint `expm1` forms. The stable `one_minus_hit` value is used
in risk derivatives and the phase amplitude denominator, preserving their
near-zero scale. Constants are fixed; this is not a generally conditioned
solver for arbitrary drift, diffusion, or discount parameters.

The independent qualification includes exact-binary64-input high-precision
field values, boundary/ODE identities, reflected FV stationary linear solves,
mesh-refinement diagnostics, the unit upper-cell return, all transition
columns, nonzero-escape rejection, and a prescribed moving-boundary mass
comparison. Even a complete pass establishes only those numerical properties.
Training quality, network stability, scalable sensitivities, and superiority
over another architecture remain separate research questions.
