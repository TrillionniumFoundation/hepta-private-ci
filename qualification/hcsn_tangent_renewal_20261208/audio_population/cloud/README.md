# Official Colab transport and three isolated scientific seeds

This directory prepares the execution wrappers for the already frozen
`full-population-audio-cal-dev-v1` study. It does not change any model, training
protocol, source-manifest role or input-array byte in the scientific bundle.
Preparation is not evidence of cloud execution or a model-quality result.

## Frozen package and publication boundary

The input zip has 617,491 bytes and SHA-256
`4919cf9a4cd96fc36b5726a93cc9355bfeef7466e91a47a66d24991120bc2b60`.
It contains 20 source roles, their manifest, and exactly the four calibration
and development NPZ files. The wrapper never decodes those arrays. There is
no test split, pretrained receiver or Torch dependency.

The mother archive and generated base64 transfer sources remain temporary
transport files outside the Git-backed research tree. The reusable source
generator, seed runner, execution protocol and `TRANSPORT_MANIFEST.json` are
reviewable and publishable. The manifest records the exact byte hash of every
generated official-source file without embedding its data payload.

Provider accounts, host aliases, provisioning identities and scientific job
IDs are operational records held separately; they are not included here.

## Preparation

Run the helper with the frozen mother archive and a temporary output directory
outside the research tree:

```bash
python cloud/build_transport.py --bundle /path/to/audio_population_cloud_v1.zip \
  --output /path/to/temporary/audio_population_transport_v1
```

It produces four transfer sources, three independent seed sources and a
transport manifest. Each raw transfer chunk is at most 180,000 bytes. The
largest generated source is 241,458 bytes, below the official 256-KiB source
limit. Preparation performs syntax and identity checks and does not execute a
source, start a model or make a remote request.

The four chunks have lengths `180000,180000,180000,77491`. On the allocated
Colab CPU they are written under:

```
/content/hcsn_audio_population_inputs/<bundle-sha256>/
```

A transfer accepts an existing chunk only if its bytes are identical. It
rejects mismatches and symlinks, verifies the written bytes, and produces a
small JSON receipt. Transfers have no fitting side effect.

## Dispatch order and retry semantics

After publication and the coordinator's explicit dispatch greenlight, use the
official launcher through the existing provisioned CPU/kernel identity. Do not
allocate a new account or runtime to avoid an uncertain result.

1. Submit, run, inspect and fetch each of the four transfer roles sequentially.
2. Verify all four receipts and chunk identities.
3. Submit and execute seed 271, fetch its artifact and independently check its
   full hash before moving to the next seed.
4. Repeat for seeds 577 and 911 in that order.

Each role receives one fixed request key. An unknown operation is reconciled
under its original key and job identity; it is not repeated under a new key.
Each seed has an independent source file, receipt, output directory and zip.
There is no combined seed selector, quality-based continuation or automatic
scientific retry.

## Scientific wrapper

`seed_runner.py` reassembles and checks the complete bundle, checks the
scientific source-manifest and training-protocol hashes, and checks every
source and input role. It then starts only the declared inner driver:

```bash
python -B audio_population/run_audio_comparison.py \
  --data inputs --output run_SEED --seed SEED
```

All three BLAS/OpenMP thread environment variables are one, and the unchanged
driver independently verifies thread-pool limits. The driver still owns all
four 30-process-CPU-second budgets, parameter updates, numerical gates and
calibration/development scoring.

The official outer wall cap is 600 seconds. The wrapper gives the child
540 seconds, then attempts SIGINT with 15 seconds for the driver's caught
failure path, followed if needed by TERM and KILL with five seconds each.
This leaves time for receipt and artifact packaging. The wrapper records the
actual child exit state, timeout signals, child CPU including interpreter
startup, and its own wall scope. These clocks complement the inner scientific
`FULL_CLOCK.json`; none is relabeled as a fixed amount of actual CPU consumed.

The per-seed workspace is created once under a content-addressed run root.
An existing workspace causes refusal to fit again. It is not deleted or reused
for another attempt, which prevents an accidental wrapper reentry from
silently repeating training.

## Artifacts and failure scope

Every completed or caught-failure run produces the seed's declared zip with:

- `WRAPPER_RECEIPT.json`, including source/bundle identities, clocks and file
  inventory hashes.
- The original child stdout and stderr.
- All reached scientific outputs: checkpoints, seals, per-panel predictions,
  complete results or partial/failure receipts as actually available.

A failed child remains a failed scientific run even if its partial artifact
is successfully transported. A final numerical mesh qualification failure is
retained separately from process completion, with no model retuning. Storage
loss or an uncatchable outer process termination can still prevent packaging;
the wrapper does not promise a receipt after destruction of its runtime.

Once a seed artifact is fetched and its hash is checked, its local path is
handed to the independent numerical-recount agent immediately. The next seed
does not wait for quality feedback, and a result cannot change the remaining
predeclared protocol.
