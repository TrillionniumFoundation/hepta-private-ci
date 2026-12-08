# Additional matched anchored controls

This protocol is fixed before this experiment runs. It is an explicitly post-pilot
mechanism control, added after inspecting the first seed of the parent five-arm
campaign. It is not part of that campaign's original preregistration and the common
development partition is not an untouched test set.

## Question and fixed comparison

The first parent seed showed much better optimization after a QVI readout coordinate
change. To distinguish that conditioning effect from the specific QVI dynamics,
apply exactly the same coordinate change to the existing `frozen` and `memory`
cores. Here `frozen` means the parent model's fixed pricing boundary; its neural
parameters remain trainable. It is different from the frozen-representation ridge
baseline in the separate label-only variable-projection study.

The added arms are `frozen_anchored` and `memory_anchored`, with seeds 271, 577 and
911, in that order. Each core retains 166 trainable parameters, initialization,
topology, all temporal updates and 80 ticks per observation. No parent batching
optimization is included. The forward pass makes two separate calls to the core:

    features = core(x, return_features=True)
    anchor_features = core(anchor, return_features=True)
    logits = ((features-anchor_features)/scale) @ readout + offset

The spatial-zero anchor retains the input's fixed temporal coordinate. `scale` is
computed on the 5999 training rows only at initialization, with population standard
deviation and a 1e-4 lower bound. Initial readout and offset are transformed so the
initial function equals each respective original core's function. The anchor is
recomputed at every forward pass and its parameter derivatives are retained.

## Data, optimizer and selection

Only the original 7494 Pendigits training rows are packaged, with SHA256
`f2fa113df27bcb7b79f8131e0477b7560b5d44c6788aeccd9bbe92bcb9e47160`.
The identical stratified split uses seed 20261208851, 5999 fit and 1495 development
rows. No official test rows are loaded. Each arm trains for exactly 20 epochs,
batch size 256, Adam learning rate 0.02, gradient-norm clipping at 5, FP32, one CPU
thread and deterministic algorithms. Shuffle RNG seed is model seed + 1000000.
The selected checkpoint is the smallest development cross-entropy at epochs
0, 5, 10, 15, 20, with earliest tie. Every evaluated checkpoint and the complete
optimizer/RNG state after each epoch are retained. Thus this is a development
comparison with the parent campaign, not a fresh held-out generalization claim.

## Qualification and cost

Before task training, run the unchanged full age-queue qualification against the
pinned original implementation and independent NumPy oracle, followed by the new
coordinate qualification for both cores. The latter checks initial-function
parity, all seven parameter tensor groups, and an all-input directional derivative
against central finite differences on synthetic input. All source hashes are
recorded. Each training arm independently verifies initial-function parity to its
own untransformed core. No tolerance adjustment follows the observed result.

The provider is explicitly Kaggle CPU (explicit authorized account), a new authorized request after the
previous no-BP bundle was completely collected. Requested provider wall limit is
2500 seconds, internal whole-launcher budget is 2440 seconds. Each seed uses an
independent source/result directory and a subprocess, with at most 800 seconds
and the remaining total budget. Qualification and coordinate-check subprocess
limits are 150 and 90 seconds. Whole-launcher wall and child CPU time, per-stage
costs, timeouts, partial reports and all model files are retained. Training is
never shortened and successful provider completion alone does not count as
scientific completion. The output bundle reports success only when both gates and
all six complete 20-epoch arm reports pass.

## Source provenance

`PARENT_SOURCE_SNAPSHOT.json` records the parent source copy before modifications.
The only scientific changes to its training code are selecting these two arms and
parameterizing the existing anchored wrapper by its core arm. Metadata, exact
qualification gates and fresh-run resume rejection have also been made explicit.
The model/operator source and the original training update remain unchanged.
