# Dyadic binary-belief bank with a static atom

One directly authored 64-hypothesis candidate, designed after the rejected
regime panel as a generic coverage response. It has not been scored on that
panel. `compile_profile()` takes no arguments and constructs
`p_j=(17+2*j)/32`, `h_i=i/16`, for j,i=0,...,7, with reliability outermost.
Each sign stores prior unit 7 at h=0 and unit 1 otherwise. Total mass is 224;
the static family and dynamic family each have normalized prior mass 1/2.

The model has 896 F32 words: 128 prior, 256 transition, 256 emission and 256
canonical readout entries. Conditional columns sum exactly to one from stored
F32 values. F64 inference normalizes the complete 64-by-2 joint log state.
There is no random initialization, fitting, gradient optimizer or GPU training.
Observation updates change state, not model weights.

The parent is the original 12-hypothesis numeric bank, not the rejected regime.
New state requires genesis or complete observation replay. The module uses the
existing `hepta.numeric-belief-weights.v1` codec and numeric runtime.

## Frozen identities

Initial freeze: 2026-12-31T13:40:35.348792+00:00, before new scientific scoring.

| Item | Identity |
|---|---|
| Model | `ecd42dad76d0127df1bbaf4de5ffc53c93fde481a3dc71e5b6ddcf20a0c6605a` |
| Parent | `ed3bb0b61218862191b93a6acf3ee8ca1be8c317f562a506d4e26d4d94ee9dff` |
| Numeric runtime | `e13a6d1c8fb72e215a20316be9d20d89736a461086083794975e61a9c026b2ee` |
| NPZ SHA-256 | `377d21750d76ea04e1ac6e82856f2210d4d58d8ae8d402005fd8d161df71d278` |
| Raw F32 SHA-256 | `3daf9dbfc9619ded705926d274b54887919a0395dd453db27c931e5780a37650` |

Payload: `evidence/dyadic-spike-frozen/dyadic_static_spike.npz`, 5,045 bytes.
`FROZEN.json` binds compiler, freeze, tests, qualifier and numeric dependencies.
Scientific evaluation must load these exact bytes. Six mechanical tests passed
with zero failures/errors/skips, including exact rational latent-path
enumeration, byte round trip, absence of compiler task/RNG/file inputs and old
state rejection. The record is `evidence/dyadic-spike-mechanical/QUALIFICATION.json`.
Mechanical checks do not establish task quality.

```sh
python -B -m tools.hcsn.dyadic_spike_belief_20261231.qualify --output /tmp/dyadic-check-new
python -B -m tools.hcsn.dyadic_spike_belief_20261231.freeze --output /tmp/dyadic-freeze-new
```

Regenerated freeze timestamps differ; compare payload and model identities.
No task retention, semantic foundation-model capability or production adoption
is claimed. More grid coverage adds prior cost; stronger static mass may hurt
dynamic inference. Fresh confirmation must resolve the finite-task tradeoff.
Native quantization and owner adoption require separate admission evidence.
