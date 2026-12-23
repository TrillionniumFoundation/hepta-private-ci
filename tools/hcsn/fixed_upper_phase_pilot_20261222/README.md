# Two-state phase network pilot

This is a separate exploratory PenDigits experiment for the fixed-clock
two-state network. It does not alter the probability-renewal pilot or the
history probe. `PROTOCOL.json` was reviewed and sealed before real fitting;
`run_seed.py` requires its explicit SHA256 and published frozen commit. The
selected route is ROG CPU under the predeclared fallback because the task-owned
Colab history request is in allocation-release recovery. All five seeds use
`rog-python3.14.4-numpy2.3.5-scipy1.16.3-blas1` serially. The scientific
configuration is identical to the candidate that passed synthetic qualification.

## Fixed experiment

All five seeds (11, 29, 47, 71, 101) use the existing 128 fit and 256 development
examples, each with eight original observations and five inputs. Each network
has two layers of three cells. The macro time step is 0.8 and each layer takes
four RK4 substeps under its held drive. The 12 physical state coordinates start
at `(x,v)=(-.2,-.2)` for every cell and every example.

Physics, `b=-.5`, and `B=6.2594850859985565` are fixed. Only 30 affine input
matrix/bias coordinates can change. The readout sees six final top-layer
Call/Risk values and an intercept, for 70 head coordinates.

| Arm | Trainable coordinates | Fixed endpoint |
| --- | ---: | --- |
| Initial phase network | 0 | Initial body and head |
| Frozen phase CE/Newton | 70 | Stationary head or fixed 30-iteration limit |
| Joint phase Adam | 100 | Exactly 60 updates |
| Fixed six-state tanh reservoir CE/Newton | 70 | Stationary head or fixed 30-iteration limit |

The phase and reservoir frozen arms share the head width and the number of
fixed affine parameters (30). Their dynamics, state counts and computational
costs differ. Joint Adam has a larger trainable space.

Initialization consumes one PCG64 stream in the exact order U0, bias0 noise,
U1, bias1 noise, head. The protocol specifies each scale and reference message.
Reservoir initialization and batch permutations use separate seed offsets
10000 and 20000.

## Objective and development use

Each representation uses its own initial fit mean and population standard
deviation, floored at 1e-4. Phase statistics stay fixed during joint updates.
All heads share the initialized random head prior. Frozen CE uses summed CE
plus half the squared distance from that prior, with lambda one. Joint Adam
uses mean CE plus the protocol's head and body prior penalties, one global
gradient clip, and the original pilot's learning rates and batch sequence.

Every fitting endpoint is locked before any development representation or
score is computed. All seeds, optimizer failures, budget failures, traces and
partial output prefixes are retained. There is no development selection or
silent scientific retry.

The original probability pilot's five outcomes and history seed 11 were
already known before sealing this candidate. The development set is exposed.
History seed 11 improved from 127/256 correct with HCSN last-step6 to 205/256
with HCSN history48, while reservoir history48 reached 220/256. These results
and their audit identity are recorded as prior evidence; the phase candidate's
scientific settings were not changed in response to them.

## Computation and artifacts

The protocol permits a verified ready task-owned Colab/Kaggle CPU route, with
ROG CPU available before the first fit when cloud resources are unavailable or
a prior request is in transport recovery. Select and record one environment
for all five serial seeds. Every route uses one BLAS thread, a 555-second
science budget and 45 seconds reserved for artifact packaging. Times from a
new environment cannot be treated as directly comparable to the original
sunfo pilot.

The final CLI is:

```bash
python -B run_seed.py --seed 11 --data DATA_DIRECTORY --out NEW_OUTPUT_DIRECTORY \
  --protocol-sha256 SEALED_PROTOCOL_SHA --frozen-commit FROZEN_COMMIT \
  --execution-route rog --environment-id rog-python3.14.4-numpy2.3.5-scipy1.16.3-blas1
```

Each `PHASE_SEED_N.zip` contains exactly RESULTS.json, TRACE.json, PARAMETERS.npz
and OUTPUTS.npz. It includes source/data identities, complete Newton and Adam
traces, fixed and learned parameters, logits, macro endpoint state/channel
trajectories for the initial and joint endpoints, reservoir histories, and
per-phase wall/CPU timings. Individual RK4 stage snapshots are retained by the
network during forward/reverse evaluation; they are not duplicated across all
examples in the experiment artifact.

## Synthetic qualification

`qualify_assembly.py` uses three generated examples and performs no dataset
loading, optimization or fitting. It checks the composed CE/prior objective
against independent logaddexp algebra and central differences for all 100
body/head coordinates, with standardization held fixed. Its report records
the scientific configuration projection separately from protocol metadata,
so sealing metadata does not silently change the tested objective.

These checks establish finite-step implementation consistency. This pilot
does not by itself establish biological spikes, adaptive free boundaries,
a BP replacement, a training-speed advantage at matched quality, or an
advantage over Transformers, encoders or multimodal models.
