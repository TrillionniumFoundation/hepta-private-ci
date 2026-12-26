# From raw owner inputs to served Q24 decisions on eight processes

Continue the public [direct readout](../direct_shards/PLAN.md) with the
same six target panels and the primary equal-volume donor mixture only.
Each trial starts from untrained workers fed their own whole-task rows
by a trusted replay client. Start eight fresh spawned processes together,
pre-connect local Unix stream pairs between client and each worker and
between workers 1 through 7 and worker 0. Reuse processes across trials,
replace all model state each trial, send no array through process
arguments. No network or payment. Lock inputs, models, code and transport
checks before executing the public replays.

## Three arms, three repeats per panel

Dispatch the same sparse raw inputs and packed prior training labels to
all eight owners on every arm. Report this instrumentation separately.
Each of the seven non-root owners then sends one of the following to
worker 0. Charge complete frames including counts.

- Sparse upper-triangle and right-hand-side statistics.
- The same raw owner rows with labels.
- An individually fitted model with row-proportional regularization.

In the first case solve the common penalty-4 equation at the root. In
the raw case reconstruct per-owner statistics at the root, aggregating
in the same fixed owner order before the same solve. The raw arm runs
a centralized Q24 service. The other two arms distribute the resulting
Q24 model's 40-column shards directly from the root to the seven other
workers and require matching acknowledgements before serving. The
model-averaging arm uses the previous row-weighted estimator and may
give different predictions. Include the original full binary64 snapshot
and upload counter to the client for audit as extra traffic on all arms.

One request per held-out task. For distributed modes send each worker
only its sparse 40 columns, including the root's own input. Return seven
signed seven-byte partials per row directly to the root. For the raw
central arm send the root all 320 columns. Return one clipped eight-byte
probability per row. Include model distribution, row payloads and all
20-byte application headers. Include process start and stop handshakes.
Reject incomplete, wrong-version or wrong-sequence frames.

## Checks

Require equality to the previously frozen binary64 fitted or averaged
coefficients, exact integer agreement for every per-step decision,
equal uploaded bytes with the earlier serialized model, agreement
between centralized and split inference for the same pooled head,
and repeatability across trials. Separately record model averaging's
loss and decision changes. Measure actual training and end-to-end
inference wall time on local sockets including client encoding and
decoding. Rotate mode order. Include quantile latency, trial totals
and process startup. Report failures. These are separate logical owners
on one machine, all supervised by a client which knows the data.
