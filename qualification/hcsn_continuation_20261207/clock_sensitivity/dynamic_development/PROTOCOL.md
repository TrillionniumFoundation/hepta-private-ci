# Separate dynamic-prediction development protocol

This study does not change or complete the original v2 six-seed confirmation.
The missing original seed 860239 remains UNKNOWN. All results here are DEV.

## Questions fixed before data or targets are observed

Does the frozen HCSN fast state add prediction value when a target truly evolves
between events and depends on earlier writes, while an independently protected
slow path retains the last observation? Compare all nine original arms, a
state-matched ordinary linear reservoir, and ordinary Hold plus observed event
ages. If standard controls explain the prediction quality, report that result.
Do not tune the static-memory task or weaken thresholds to find HCSN benefit.

## Independent target processes and time

Nominal time step is 0.025 seconds. Each trajectory has 96 steps (2.4 seconds),
two initial payload writes, and six subsequent marked events at fixed bins plus
declared seeded jitter. Payloads lie in [-1,1]. The world starts at (0,0).

Linear family: dz_a/dt=-0.7 z_a+u, dz_b/dt=-1.3 z_b+v, evaluated exactly for
each piecewise-constant input interval. Nonlinear family:

    dz_a/dt = -0.7 z_a + 1.5 tanh(1.2u + 0.4v + 0.5z_b)
    dz_b/dt = -1.3 z_b + 1.2 tanh(1.1v - 0.3u - 0.4z_a).

Its reference uses RK4 with ten substeps per nominal interval. Before fitting,
check the first sixteen training trajectories against twenty substeps at every
training query time; abort if maximum target difference exceeds 1e-8. The target
generator imports no cell model. u and v are observed payloads times their
observed validity markers. Every encoder gets that same canonical event stream.
Queries are separate reads and do not enter fast or slow state transitions.

Training population 900101 has 256 latent trajectories; validation 900103 has
128. Query times are 0.8, 1.4 and 2.0 seconds. Both actual internal meshes
0.025 and 0.0125 are used, yielding six paired views. After all selected heads
are sealed, generate DEV-check population 900107 (256) at 1.0, 1.7 and 2.4
seconds on the same two meshes. No decoder selection follows that observation.
Hidden seeds are fixed to 860201 and 860203; neither is selected from this task.

## Controls and actual budgets

Each original probability arm and ordinary tanh retain their frozen hidden
parameters. The ordinary linear reservoir has 224 states and the same 240 stored
input/bias/recurrent coefficients (232 active because the query channel is zero).
A fixed normalization bounds the feedback proposal's infinity norm by 0.75;
it is an engineering stability normalization, not a learned parameter. Its
feature map is the ordinary tanh arm's same 28 x 3 map. Fixed geometries and
coefficient counts are reported separately from trainable coefficients.

Every prediction family receives 24 fast/time features plus the same four
observed slow values/ages. Hold+age uses a declared 24-feature basis of current
payload factors and age polynomials/exponentials. It has fewer persistent state
variables; nominal feature width alone is not called equal compute. Its one
seed-independent fit is reused across the two hidden-seed comparisons.

For each target family there are 32 candidate ridge/mesh fits per predictor:
eight fixed ridge values x four fixed mesh penalties. Each candidate has two
28-feature affine outputs, 58 fitted scalar coefficients. Select ordinary by
worst validation coordinate/view NMSE, then select mesh stability subject to
every coordinate/view MSE retaining within 5% plus 1e-10. Record all candidates,
hidden state sizes, setup/build time, forward time, fit time and reused work.
Expected unique fits: (20 seed-dependent predictors + one Hold+age) x two
families x 32 = 1,344 candidates, each with two output right-hand sides.

## Protected memory and limits of the proof

Use the already fitted ordinary Hold memory head in a separate immutable owner.
Every prediction-learner publication is restricted to its own parameter block
and checks the memory-head byte digest. This is ownership separation and
checksum rejection, not a general optimizer projection. Compute the saved head's numerical
Lipschitz and FP64 readout bounds on |payload|<=1, q in {-1,1}; these bounds must
remain unchanged after all actual learner updates. Fast-state activity cannot
enter the memory read API. This is readout-parameter noninterference, not a proof
of global learner stability; R, event detection and the write rule stay frozen.

## Decision rules

Report both tasks, all query times, both output coordinates, both meshes and
every original arm. A claim of HCSN-specific incremental utility requires mean
NMSE at least 10% below each ordinary tanh, linear and Hold+age control, without
any coordinate/time/mesh exceeding the best ordinary control by more than 5%.
It must beat zero on every coordinate/view and maintain internal-mesh output
error no worse than the strongest ordinary control. Report forward-cost ratios
separately; a quality improvement purchased by more work is not a free gain.
For each task separately, first average seed-dependent MSE over the two fixed
hidden seeds at each coordinate/time/mesh; reuse Hold+age's single fit once.
Then average the twelve normalized view/coordinate errors equally. Apply the
10% rule to each of the three ordinary controls and the 5% rule pointwise to
their minimum. Also disclose the maximum matched individual-seed regression;
averaging cannot imply that every seed improved. Mesh error is mean squared
paired coarse/fine output difference, reported for each time and coordinate;
the requirement applies pointwise to the minimum among those three controls.
All such decisions are descriptive DEV diagnostics, with no small-sample
confidence claim. Forward costs use the sum of six check encoder calls for a
matched seed, with the common Hold state cost once per predictor; build, setup,
head fitting, shared cached work and target generation are separate costs.
No biological, agent-level, state-learning or RSI advantage is inferred from a
fixed-reservoir readout result, including a favorable one.
