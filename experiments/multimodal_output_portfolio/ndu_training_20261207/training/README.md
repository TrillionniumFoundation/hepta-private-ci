# Actual sampled NDU training pilot

This directory contains an executable extension of the already frozen
`sampled_training_plan_v3.py`. It runs the small four-output restoration research
model, its real categorical controller, sampled persistent Hepta or ordinary
core, and actual image/audio/video/text write/readback. It does not qualify a
foundation model, establish global optimality, or differentiate physical clocks
and codec failures.

## Frozen source and provenance

Run Python from `source/`. The exact `SOURCE_MANIFEST.json` SHA-256 is:

```
c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55
```

The manifest declares 85 files; it is the 86th file. All 79 files declared by the
previous online-portfolio manifest
`4552527d08d88ac04d0b7fe91db5ed98eb57abf49f72ce3aa7adbe8cd6ee4073`
were retained byte for byte. Their old source identities remain provenance, not
qualification results for this new worker. The original training plan was also
copied without modification. The only three new scientific implementation files
are `sampled_training_update_v3.py`, `sampled_training_checkpoint_v3.py`, and
`sampled_training_worker_v3.py`, under
`experiments/multimodal_output_portfolio/joint_hepta_20261029/`.

The new files were formatted in a fresh complete checkout with the repository's
`just fmt` requirement before sealing. The worker has independent source review;
actual runtime qualification results and their archive identities must be reported
separately. A historical claim of 55 tests in the frozen original plan must not
be copied as a new test result.

## Runtime and ancestor inputs

Use a Linux CPU Python environment with PyTorch and NumPy. The worker enforces
CPU float64 and one Torch thread, and records the exact Python, Torch and NumPy
versions. Formal training admits only a successful complete qualification from
that exact source and runtime identity. Do not substitute a different
environment's result. No GPU is needed for this small pilot.

The original `CHECKPOINTS.json` must have SHA-256:

```
8c9886d38db879fe86a6904e1c19ba19f5ed604d5db89231ef9adf4d5277c9e0
```

Place it at the ancestor cache root. Each checkpoint must then occur at its
declared relative path, for example `checkpoints/hepta-17-32/MODEL.pt`. The four
required file identities are:

| Ancestor | SHA-256 |
| --- | --- |
| hepta-17-32 | `61e71dc1f4923a6a8941592a769b857bbd2396d607c19e2f006fe3af4ea4076c` |
| ordinary-17-32 | `7be4502a00063321358734340b85fafd87ca2e13df2eaba5341e362f0c2ab98f` |
| hepta-29-32 | `9cb8143bce026ef0fc56cd7d5b2a1c1ab2591bf132de5aa12cf37622f885af78` |
| ordinary-29-32 | `338c09aab1fa35370936aac53c93868ae86f6c8d0d69e3fe23d666ff89a522ac` |

The separately supplied transport helper `ndu_checkpoint_download.py` has
SHA-256 `17cfa600c71a6040e30b014a016ed8f9967684bb4e7fb792d6a4fc3253286f44`.
Its input `PUBLIC_SOURCES.json` has SHA-256
`216b5e3c513b5d46a6b14284bb675e731a1c9443102355d21bc071783f26d147`.
That table contains the exact HTTPS URLs and byte bounds at repository commit
`7db3b8347080326ded0cba037fc770df76c94a6a`.
The helper verifies TLS, complete file hashes and bounded gzip sidecars. It
retains transport failures and permits at most three attempts at the identical
public URL before model loading. Scientific requests are never retried or
replaced. The semantic loader additionally verifies the checkpoint tensor
digest. The helper and its input tables remain outside the sealed source tree.

The checkpoint law is an explicit generator-parameter import from the older
mean model into `SampledJointGeneratorV3`. Fresh heads use seed 0. An old mean
episode is not a sampled-profile checkpoint, and these weights must not be
loaded into the unrelated `JointGeneratorV4` structural experiment.

## Component tests and complete worker qualification

First run the exact eight unittest modules declared by
`SOURCE_MANIFEST.json["qualification_component_test_modules"]`, retaining their
real stdout, stderr and result counts. The present source has 63 statically
declared test methods; only the executed unittest receipt determines the test
result.

Then run the complete 160-request worker qualification from `source/`:

```bash
python -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_worker_v3 \
  --checkpoint-manifest /absolute/ancestor-cache/CHECKPOINTS.json \
  --source-manifest /absolute/source/SOURCE_MANIFEST.json \
  --source-sha256 c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55 \
  --output /absolute/new-qualification-output \
  --role QUALIFICATION
```

Qualification comprises all four ancestors and four arms, the first replicate,
two updates per run, and five budgets per update. It exercises actual deployed
execution, differentiable replay, both parameter-group gradients, one optimizer
step per complete batch, frozen critics, retained raw core gradients, and all
16 complete model/Adam/history checkpoint round trips. Its checks include 24
same-scalar block-gradient comparisons and nonzero generator credit through the
actor's live state path. These are execution and gradient wiring checks; they
do not demonstrate task benefit.

Every output directory must be new. The worker refuses an existing directory.

## Formal training

Use the successful complete worker qualification's `RESULTS.json`:

```bash
python -m experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_training_worker_v3 \
  --checkpoint-manifest /absolute/ancestor-cache/CHECKPOINTS.json \
  --source-manifest /absolute/source/SOURCE_MANIFEST.json \
  --source-sha256 c1f5efcc2d10876a9280472e9c6d32833d32d76be9e015889f8828a6399fbf55 \
  --qualification /absolute/qualification-output/RESULTS.json \
  --output /absolute/new-training-output \
  --role TRAIN
```

The complete design is four ancestors × two replicate seeds × four registered
arms. Each of the 32 runs performs 32 updates, each using one actual request at
each of 65, 90, 115, 140 and 190 service credits. Horizon is three actions. This
is 5,120 formal training requests. All order, source and noise keys come from
the original frozen plan; arm and ancestor are excluded from paired source and
noise keys. Data role namespaces separate QUALIFICATION, TRAIN, SELECTION, DEV
and GRADIENT.

For finite cloud jobs, pass repeated `--run-id` arguments for preassigned
contiguous groups of complete runs in the plan's `all_runs()` order. Each
selected run still executes all 32 updates. Do not select runs by observed
results, restart unsuccessful scientific requests, publish a timed-out partial
run as its endpoint, or report separate shards as the full 32-run population.

The objective is the service-return exponential-moment loss plus a 0.05
pre-emission supervised anchor. The actor and generator receive separately
registered risk weights. The `(1, 0)` actor-risk arm is a blockwise intervention;
it is not claimed to be the joint gradient of a single scalar objective. The
anchor updates both groups in every arm. Critic parameters remain frozen. The
history baseline is frozen before all five requests and committed only after a
complete successful update. Generator credit retains the actor's dependence on
the live recurrent state.

## Retention, failure and recovery limits

Every planned request, attempt, returned row, actual media, core trace,
trajectory, audit close, raw core gradient, update receipt and checkpoint is
retained. Attempted, returned, sealed and committed counts are distinct. A
returned episode failure finishes the five-request batch and rejects the whole
update. An uncaught preflight or I/O exception stops the affected run, records
unattempted and attempted-but-unreturned requests, and does not replace them.
Other preassigned runs remain eligible to execute.

Complete model/optimizer/history exports occur at updates 0, 8, 16, 24 and 32.
A latest full recovery checkpoint is also written after each committed update;
only this worker's superseded non-export recovery payload is removed, after the
new pointer is committed. Checkpoint restoration is exercised by qualification.
**The CLI has no automatic resume entry point.** Formal cloud work must be
partitioned into complete runs that can finish within the job limit.

The worker explicitly reports that SELECTION, DEV and gradient diagnostics are
not completed by training alone. The original plan requires all 32 final
endpoints plus all four initial sampled imports; a strong fixed comparator is
selected using the separate SELECTION role and evaluated on DEV alongside
dynamic, greedy and STOP. Those stages use a separately sealed evaluation
extension so training qualification does not change retrospectively.

## Serialization correction and retained first qualification

The first worker source, `6f33707e4b1c6bc7b70793cf5c86c748531d2d3e48cbaaad821147201b8400b6`,
was retained unchanged. Its runtime binding stored `torch.__version__` directly;
that value may be a `TorchVersion` string subclass, which is not admitted by
`torch.load(weights_only=True)`. This version converts all version values to
plain strings before serialization. It retains safe loading and requires a new
complete qualification. The old worker manifest is included as
`PRIOR_WORKER_SOURCE_MANIFEST.json`; an old qualification is never promoted as
qualification for the corrected source.

## Recorded execution status

The [qualification and training evidence](../evidence/qualification_training_v1/README.md)
records the actual successful same-source/runtime qualifications and the complete
32-run training population. Scientific source bytes are unchanged. Held-out
SELECTION/DEV and complete gradient diagnostics are reported only when their
separate complete-population results are available.
