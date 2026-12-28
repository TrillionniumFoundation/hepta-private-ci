# Frozen one-case Colab preparation

The prepared revision is 8ed2a476e0b334a78713bdf7a38d16776d40b95e, protocol v2.
PREPARATION_PREFLIGHT_8ED2.json contains the publication-ready combined preflight
record and all twelve capsule hashes. Development has seed 6203 at levels 0/1/2;
qualification has seeds 8201/8202/8203 at those levels. Both use the exact
three arms nominal/latent/oracle and twelve source files; no GN module is included.
The current generated files are under capsules_8ed2a476e0b3_development_r2 and
capsules_8ed2a476e0b3_qualification_r2. Earlier preflight/generated directories
are drafts, not the current publication candidates.

The preparer creates one self-contained source capsule for each selected
(mode, seed, noise-level) case. It reads seeds, levels, arms and the complete
protocol from the requested frozen commit. It never imports scientific modules,
invokes the experimental generator, resumes development or executes capsules.

## Current publication gate

The d115 source is superseded for new execution. Only protocol schema
hcsn.unknown-state.prefix-forecast.v2 can produce executable capsule files.
Older source can be used with --preflight-only to validate preparation and sizes:
that option writes only a draft manifest, never capsule files.

The main agent has supplied the final published science SHA, and must review this
generator and publish it plus final manifest/hashes before any new scientific
RNG. No staging, provider planning or execution is performed here.

The interrupted d115 development is historical: levels 0/1 were reported
complete; level 2 had a persisted latent fit, with overall completion unknown.
This preparer does not infer completion, resume that identity or rerun it.

## Next preparation command

The current capsules are already prepared. For an explicitly requested rebuild
from the repository root, use a fresh output directory:

~~~bash
python3 -B research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/cloud/prepare_capsules.py \
  --repo /workspace/scratch/f4360fd243d5/hcsn-repo \
  --source-commit 8ed2a476e0b334a78713bdf7a38d16776d40b95e \
  --published-ref refs/remotes/origin/research/hcsn-boundary-only-20261219-56b1 \
  --mode qualification \
  --output research/hcsn_boundary_only_20261219/qvi_unknown_state_v1/cloud/capsules_8ed2_qualification_NEW
~~~

Use a fresh output directory. Mode is mandatory: development uses the protocol's
development seeds; qualification uses its qualification seeds. Repeat --seed and
--level to select an explicit subset. Each generated file still runs one whole
case, preserving the frozen arm order, all arms, both starts, fitting protocol
and one exact seven-argument run_case call.

Generated directories are ignored. The main agent should explicitly publish the
reviewed final manifest.json together with the generator; generation does not
authorize execution. Once the generator or any inputs change, rebuild in a fresh
directory and publish the new hashes.

## Source inventory and fresh module admission

The twelve core source files come from the frozen training SOURCE_PATHS plus the
unknown-state runner, fitter, test and protocol. Additional GN source/test files
must be explicitly declared in one of these frozen locations:

- Runner SOURCE_PATHS, EXTRA_SOURCE_PATHS or EXECUTED_SOURCE_PATHS literal list.
- Protocol source_paths or extra_source_paths list.
- The existing source guard's literal paths.update(HERE / name for name in (...))
  within load_sources, source_paths, source_inventory or frozen_source_paths.

Bare names are relative to the experiment directory; research/ paths are
repository-relative. Imports are not guessed. All declared bytes are read with
git show from the supplied commit, never from the mutable scientific working
tree. The core inventory is retained and explicitly declared additions are
bounded to 32 total source files.

Both preparation and runtime verify lengths, SHA256, Git blob identities, actual
ancestor trees and the actual commit object. This links every source to the
specified Git commit without constructing a pretend cloud Git repository.
Existing local remote-tracking ancestry is checked; lazy object fetch is
disabled. No fresh remote or cloud Git reachability is claimed.

At execution, a fresh private directory is created beneath the task's current
workspace. Its record/source_snapshot contains only verified scientific files.
An isolated python -I -B worker rejects preloaded run_forecast, run_training,
latent_fit, qvi_dynamic and test_qvi_dynamic; verifies module admission; and
checks source bytes before and after imports. Unexpected files, symlinks or
scientific bytecode fail admission. All logs and snapshots remain under the task
workspace, not /tmp. The frozen scientific files are never modified.

## Future execution and collection

Each manifest row declares exactly two relative output artifacts:

- unknown_state_MODE_seedSEED_levelLEVEL.zip
- unknown_state_MODE_seedSEED_levelLEVEL_receipt.json

The observed route is h.process_start on rog, with executable
/home/qian-qi/.local/bin/hepta-compute. A future plan uses --provider colab
--accelerator cpu --timeout 600, the staged capsule and its two declared artifact
names. This is a contract for later review, not an execution instruction.

Source preparation and worker execution share a 540-second supervisor budget,
leaving 60 seconds under the 600-second provider cap for termination and packaging.
The owned worker receives termination on timeout, then a kill if necessary after
five seconds. There is no retry, seed substitution, protocol truncation or
optimizer change. Provider failure can still interrupt packaging; incomplete
provider status must remain unknown until independently reconciled.

The ZIP retains every persisted observation, before-forecast fit/calibration
record, forecast, result, partial failure, stdout/stderr, source snapshot,
Git proof, protocol, worker source, environment and timing receipt. An inventory
records every included file except its own circular hash. Failed fits are not
filtered. In this frozen revision this includes both independent new-trajectory
records latent_calibration0_before_forecast.json and
latent_calibration1_before_forecast.json. Archive size is expected to be under
2 MiB but is unmeasured until
execution; the explicit collection budget is 10 MiB per case.

The external receipt adds final archive size/SHA256 and packaging duration.
The internal receipt ends before archive creation. Provider allocation,
transport, collection/release, energy, API work and unpersisted failed/in-flight
counts remain unknown. Provider attribution is requested, not attested: the
collector must join the actual Hepta provider receipt.

Complete cases retain the original cases:[result] summary shape and untouched
per-case result.json. Interrupted cases retain partial files and an explicit
incomplete summary; missing counts/results mean unknown, never zero. The
independent collector must check the manifest's full expected case matrix,
source/capsule identities, all arms and failures, and must not sum repeated
per-arm common startup charges as exclusive process time.
