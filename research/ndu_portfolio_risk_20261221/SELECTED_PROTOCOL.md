# Selected-subgraph OCE continuation protocol

This is a staged continuation of `dae7559148c669a03c97645652d1a7fff97aca63`.
The research branch has advanced to `0a4fd6a33f0fdcb7301765851fd79b1c40e3ea75`;
the risk directory is byte-identical, while independent selected-path, recursive-critic,
physical-clock and four-modality source reviews have advanced. This work reuses the
existing `path_math.py` and `selected_paths.py` at that reference instead of replacing them.

## Registered question and fixed scope

Can the existing finite selected-only generator execute the same conditional OCE
model/critic gradient as the full-tree implementation, without a full tree in each
training update? Does that reduce actual measured update time, after required checks?
No four-natural-modality, BP-replacement, holdout or general NDU claim is registered.

Inputs and model are exactly the original frozen v2 runner, SHA256
`876ddfae5deb74de53b654dfa72af900595c5c752d78c36893151bd2eeb828fa`:
first 512 original training inputs, original generator/actor initialization, 320 leaves,
five route families, gamma 5 and inference MAC charge `5e-6`. No new labels are acquired.
The independent input critic receives 128 observed features, not targets or future outputs.

## Qualification before training

Forced replay compares all 320 histories for two inputs. Further tests compare complete
model and critic gradients, sequential categorical RNG, target-blind paths, iid LOO
unbiasedness with shared reward/probability parameters, and actual executed Linear work.
A deliberately forbidden `model.tree` verifies the selected hot path never calls it.
The Adam regression primes momentum before visiting only STOP: missing selected gradients
must become mathematical zeros, not skipped parameters. NaN/underflow and illegal paths
must fail, not be repaired by probability floors.

The first qualification passed eight tests in 1.965 seconds, original job
`1a29b31e40a-d253-6b9d`, exit zero. Its harmless tensor-to-scalar warning is retained;
the test assertion is subsequently changed to detach before formatting its diagnostic.
New adversarial/checkpoint tests require another frozen qualification before training.

The independent adversarial run `1a29b38c3f5-d253-6c97` actually failed four of six tests
before training: frozen-parameter momentum, legal actor underflow, exception restoration,
and overlapping counter wrappers. The original source and failure logs are retained.
Repairs skip/clear frozen gradients and use per-call shallow module views with shared
immutable parameter references, rather than mutating the original instance's methods.
The dense reference rejects underflow on its full finite law; selected checks visited
states only. These are not identical global admission domains. Pairing is qualified on
the fixed positive-law model, and the dense timing includes its explicit full-law guards.

## Six paired fits

Three batch seeds: 4103, 5207, 6301. Each uses the same 60 batches of 32 and four iid draws.
Both arms start from identical model and critic parameters and sampling stream.
Dense then selected order is reversed for the middle seed. The dense comparator also uses
sequential categorical draws, rather than the historical flat-leaf multinomial, so paired
path histories and RNG can be compared at every step. Float64 arithmetic is not promised
bitwise equivalent across different Linear batch shapes.

Use Adam, generator lr `1e-4`, actor lr `3e-4`, critic lr `1e-3`, no clipping or warmup.
Both update gradients are computed before the optimizer step. Missing gradients are
completed with zeros in both arms. The root OCE partial-gradient objective is unchanged;
neither arm computes an exact-CE oracle during updates.

All 60 path hashes and RNG states must match within each pair. Endpoint parameter and
Adam array maximum difference must be at most `1e-9`; report the actual difference.
A failed pair remains a failed result, not a reason to discard its seed.

## Accounting and restoration

Record forward/objective, backward and gradient-check/optimizer nanoseconds, complete
training-loop time including journals and midpoint saves, and total evaluation/save time.
Generator/actor Linear MACs and critic MACs are separate from inference-path costs.
No backward FLOP, power, energy or GPU measurement is inferred. CPU quotas are requested
resource limits, not evidence of an exclusive host or an all-platform speedup.

Save parameter, Adam moments/clocks, complete batch schedule and sampling RNG in NPZ
at steps 30 and 60. A fresh Python interpreter replays steps 31–60 for all three selected
fits and requires exact array/path/RNG equality. These 90 replay updates are recovery
checks, not three new independent fits. Original checkpoint bytes must remain unchanged.

## Offline all-coordinate variance diagnostic

For the same initial model and first 32 training inputs, enumerate every leaf and compute
the zero-baseline oracle-CE gradient contribution for every generator/actor parameter.
Its probability-weighted vector mean must match direct exact-CE autodiff within `1e-10`.
Report every-coordinate variances, their trace, beta[0], and the exact-gradient direction.
Compare iid5 with one draw per family, and iid10 with trace-optimal integer allocation.
The latter uses equal draw costs and exact oracle moments: it is not a practical
cost-optimal training policy. This diagnostic uses full enumeration only outside training.

## Resources and provenance

Current tool discovery has no safe Colab/Kaggle readiness endpoint. Historical provider
unknown state is not replayed or declared resolved. An independent read-only probe confirms
the existing ROG Python 3.14.4 / Torch 2.14.0+cpu environment works. Use a bounded one-CPU,
2-GiB, nice-10 task there; preserve all failures, outputs and immutable source identities.
This is direct research execution, not a schedule, repeated automation or dummy long run.
