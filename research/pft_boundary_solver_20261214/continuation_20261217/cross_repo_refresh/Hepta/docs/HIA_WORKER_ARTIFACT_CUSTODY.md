# Native artifact byte storage through the ordinary worker

The explicit `hepta.hia.native-helpers.v4` capsule connects the existing HIA
artifact executable to the ordinary one-request worker. Select its path and
exact SHA-256 through the existing administrator `native_helpers_manifest` and
`native_helpers_sha256` configuration. Public tool arguments cannot choose the
executable, capsule or filesystem roots. The public tool catalog is unchanged.

The capsule contains a v1 or v2 base bundle, the exact artifact build manifest,
its executable digest, the three fixed store operations, and every installed
production Python module's digest. The original artifact manifest retains the
complete build-source closure and its five publication inputs. The existing
checkout or installed-package source validator still runs; knowing a capsule
hash alone cannot admit another executable. All capsule input files are read
with the existing owned, single-link, nofollow, nonblocking file policy.

The v3 scheduling capsule retains its original selection and ownership rules.
It is not a supported v4 base: combining those owners needs separate composed
scope qualification. v1/v2/v3 and ambient selectors do not gain permission to
launch the artifact executable. v4 allows only `store-hash`, `store-put` and
`store-get`; generic `publish`, `verify` and `withdraw` remain separate APIs.

## Build and select

First build the artifact application and base helpers from the same completed
current-source cold report. Then bind their already-existing bytes:

```sh
python -B -m tools.build_hia_worker_artifact_bundle \
  --base-bundle /absolute/private/helpers-v1-or-v2.json \
  --artifact-manifest /absolute/private/artifact/build.json \
  --output /absolute/private/new-worker-artifacts-v4.json
```

The binder validates all source and executable inputs before creating the new
capsule. It maps no helper image and executes no artifact program. It does not
activate a service. Obtain the actual worker/backend/catalog identities with
the ordinary worker's `--installation-manifest` mode and the same capsule
selection before updating an operator profile.

## Actual ownership and failure behavior

Ordinary `AgentStore.put/get` calls enter the existing HIA artifact program.
HIA owns payload hashing, exact content verification, content-addressed file
publication, file and directory synchronization, and reads. SQLite still owns
references, request history, transaction boundaries and service recovery. This
change does not replace the whole Agent store or claim complete native MCP.

Every public put/get performs the existing full source-byte/code admission.
One put's pure hash and durable put share the same immutable admitted code.
The executable runs from the existing fully sealed, exact-readback memfd; a
mutable executable pathname is never used for process execution. The admission
also binds the original worker scope, process and thread. It cannot be reused
after scope exit or in another worker. Before and after each execution, the
capsule, source and executable identities and selector namespace are checked.

A failed post-execution check does not authorize replay. Content may already
exist; no successful result is returned to the store for new reference issuance.
The ordinary worker retains its original unknown-outcome and request replay
handling. An operator must restore the exact admitted bytes before observing
an existing request. No new request key is invented to recover uncertain work.

## Qualification

Run the source-only controls explicitly:

```sh
python -B -m unittest -v \
  tests.test_hia_worker_artifact_bundle.WorkerArtifactSourceTests \
  tests.test_hia_worker_native_helpers.WorkerHelperSourceTests \
  tests.test_hia_worker_scheduling_bundle.WorkerSchedulingSourceTests \
  tests.test_hia_artifact_publication_route.PublicationRouteSourceTests
```

The new source controls use explicitly non-executable fixtures. They exercise
capsule pinning, complete-source-validator refusal, symlink/FIFO/hardlink and
permission refusal, scope isolation, real memfd seals with intercepted process
creation, and failure after an observed return. They are not native HIA results.

After a complete matching-source cold run on Linux x86-64, run the real worker
scene with a fresh evidence directory:

```sh
HEPTA_HIA_WORKER_ARTIFACT_COLD_REPORT=/absolute/new/cold.json \
HEPTA_HIA_WORKER_ARTIFACT_EVIDENCE=/absolute/new/v4-worker-evidence \
python -B -m unittest -v \
  tests.test_hia_worker_artifact_bundle.WorkerArtifactNativeTests
```

This requires `strace` at `/usr/bin/strace`, and the Python packaging build
dependencies already installed. It builds the real native publisher and identity
helper, invokes the ordinary worker, and retains stdout/stderr, operation
observations and syscall traces. The worker checks actual publication,
`hia_read`, restart replay and same-key conflict while refusing hosted payload
hashing and reads. Traces must show the sealed descriptor being executed by a
real child and the child completing its file synchronization and publication.

The same controls run again after a real wheel build and `pip install` into an
isolated destination. Those workers run outside the checkout with `-I -S`,
refuse authoring/test imports, and verify every imported product module belongs
to the installed package. The gate also reuses the original store kernel tests
against the same cold-built executable for binary/multichunk durability,
file-before-link/directory-after-link synchronization, and both fsync error
boundaries. It does not rebuild a different native program for those controls.
Actual Rust MCP/SSH delivery and installed service activation still require
their own exact-source observations.
