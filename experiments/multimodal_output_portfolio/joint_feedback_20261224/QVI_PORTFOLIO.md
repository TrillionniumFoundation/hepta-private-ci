# Initial conditions of an eight-cell first passage process in a four-output policy

Pin the independent initial state work at
40f21f7272b02c6e70fd0a237420f6eff1838530, in the hepta-neuron Rust package
and experiments/multimodal_output_portfolio/hepta_initial_state_20261225.
Rebuild the unmodified example offline on the entire codex-rs subtree.
Qualify the double precision operator against the independent implementation
for cold and full-simplex initialization, the dense terminal score, and the
initial plus through-time chain. Compare the native example and the same
reference, with every probe input, every tick, terminal features, logits and
initial pullback checked. No qualification input is a training example.

## Predefined experiment

Use the earlier ORIGIN path with trainable initial slopes for every arm.
Keep the optional two bits, balanced fit, exchange, scales, grammar, physical
writer, prices, optimizer, training rows, risk profiles, rounding and panel
weights. No sensor-session routing or incremental analog forecasts here.
No edits to the original Rust example. Use a trainable 15 by 5 projection
followed by tanh of each available coarse prefix token. Remove the two
private bits before projection. No targets, names or future frames. Each
projected signal is held for four ticks. First token also drives an optional
8 by 6 affine residual of the eight initial boundary logits. Its initial
parameters are zero. An input-independent baseline retains the same eight
trainable default boundaries, and masks every residual and its gradient.

At each of the four decision dates use the mean of the normalized last four
boundaries from the first tick through now, concatenated with their current
values. Use the same 8 by 46 affine output layer in every arm. The model's
historical ten logits are only used in the mathematical probe. Actor, plan
and total holdings are unchanged. The base output writer starts from all
three measured physical channels plus a grammar prior. The population
initializer is a second path with the coarse information only. Altering
the additional bits or exact measurements while preserving coarse history
must not change the initial population, orders or the actor.

Use two matched recurrent backbones. In one, each of the eight bounded
scalar states feeds two ordinary sigmoid responses of its signed normalized
value with opposite signs into exactly the same relaxation, gain, feedback
and cross-cell map. In the other, use the full HCSNQ001 probability law,
including first passage, loss to the right, refractory delay and smooth
moving reset. Both have the same parameter count, dates, readout, and
inputs. Report the difference in computation. Evaluate all 3 seeds, 2
backbones, 2 initial encoders, and 2 risk rules. Run 192 updates. Share
initial weights within a seed. Use the previously released T4 workflow
after preflight and a fresh bound plan, no second submission of a failed
or uncertain allocation. Limit one T4 attempt to 540 seconds within
15 GiB. If unavailable, use resumable CPU blocks of four independent
fits that pass the dense-gradient comparison. Never call CPU training
a Rust or GPU execution.

Primary comparison at a common recursive price is input-dependent minus
input-independent population initialization on the full law, with optional
purchase menus refitted only on training. Secondary comparisons include
turning off the adapter at evaluation with the same policy, turning off
exchange with and without optimizing purchase on training, and recording
the recourse effect separately from the value of a finer observation.
Report the four backbone-by-training-risk contrasts under each initializer
and the comparison to the prior learned ORIGIN model. Test all five
previously used panels only. No new groups. No claim of superiority on an
independent population, unrestricted optimality, or native training by
virtue of a native mathematical probe. Keep a failure or inconclusive result.
