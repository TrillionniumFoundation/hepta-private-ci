# Optional deployment of published parameter artifacts

`artifact_provider.py` is an independent provider profile beside the frozen v2
provider. It imports and runs published tables through the qualified portable
loader, preserving the v2 exact budget ledger, nine Q24 features, protected
physical state, generation fences, and read-only original-result protocol.
It does not monkeypatch a global restore function or modify the v2 source.

## Three separate identities

| Identity | What it binds |
| --- | --- |
| `parameter_identity` | Actual bank coefficient/layout content, dynamic/event/prediction tables, budget alpha/topology tables and exact costs; excludes generation counters |
| `artifact_identity` | The complete published parameter document, including component identities, generation metadata and the declared v2 interface |
| Provider `model_identity` | The deployment code contract and the explicitly pinned published artifact |

The parameter identity allows a rollback to demonstrate that the original
coefficient content was restored, even though publication and bank generation
counters advance. The artifact pin binds the publication's actual content.
The deployment identity prevents a different implementation from silently
continuing an existing store. None of these hashes authenticates a caller.

## API

```python
artifact = author_artifact()  # Literal v2 declarations; no optimizer or samples.

loaded = load_artifact(
    artifact,
    expected_artifact_identity=PUBLISHED_ARTIFACT_ID,
)

provider = ArtifactProvider(database_path)
result = provider.initialize(
    scope,
    artifact,
    expected_artifact_identity=PUBLISHED_ARTIFACT_ID,
    prior_ready=0.4,
    budget_q24=8 * (1 << 24),
)
```

`PUBLISHED_ARTIFACT_ID` comes from the producer's publication manifest or the
operator's pinned deployment configuration. Reading an untrusted document's
self-declared hash is not an independent publication pin. The source artifact
is limited to 262,144 serialized bytes. Initialization consumes its actual
persisted tables and stores the same complete artifact in the journal.

`author_artifact(coefficients=None, authoring_generation=1)` optionally accepts
four explicit `execution_cost` coefficients. It performs literal compilation,
not fitting. A receiving machine does not replace those published alpha tables
with its own newly compiled tables.

`load_artifact` first checks the complete publication pin, then validates the
bank and imports actual skill/budget weights through `portable_weights.py`.
It independently compares **all declared input/physical tensors** against the
v2 law and current typed prices. It never compares the whole imported skill
identity with a fresh local alpha compilation. The existing exact-rational
alpha error bound and all exact cost/topology checks remain in force.

## Objective lifecycle

`read(scope)` and `mutate(request, scope)` use the same revision/generation
envelope as v2. Encode input and output wire schemas remain
`hcsn.shared-encoder.bridge.v2`, with the same nine Q24 coordinates and local
scope binding. Internal journal state has a separate artifact-provider schema.

Cost proposals accept only `{"coefficients": [bias,time,energy,resource]}`.
They create an explicitly identified candidate artifact while leaving the
active artifact, posterior, time, and historical spending unchanged.
Adoption requires both the returned `candidate_id` and
`expected_artifact_identity`; the candidate must preserve protected bank
columns and physical tensors, and advance the bank generation by exactly one.

Rollback requires `target_revision` and `expected_target_artifact_identity`.
It restores the historical bank coefficients and actual historical alpha
bytes, republishes their generation metadata, and advances the outer
publication/bank counters. It does not recompile historical alpha tables, reset
the posterior, rewind time, remove observations, or erase already-incurred
costs. The resulting parameter identity equals the old coefficient identity;
the newly published artifact/deployment identities reflect the new epoch.

The scope remains local advisory control. It is not production admission,
caller authentication, or permission to execute external actions.

## Original-result recovery

`read_original(database_path, scope, original_wire_request)` delegates directly
to the frozen v2 `readback.read_original`. Its CLI `--recover` branch executes
before constructing an `ArtifactProvider` or any SQLite writer. It can return
the exact old response after later cost adoption/rollback, because it reads
the original committed record rather than running inference at the current
state. Missing requests report `found=False, executed=False`. A missing
database is not created.

CLI examples, from a checkout containing the frozen v2 dependencies:

```bash
python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.knowledge.portability.artifact_provider \
  --author-out /absolute/path/to/new_artifact.json

python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.knowledge.portability.artifact_provider \
  --db /absolute/path/to/store.sqlite --scope experiment \
  --init --artifact /absolute/path/to/new_artifact.json \
  --expected-artifact-identity PUBLISHED_SHA256 --budget-q24 134217728

python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.knowledge.portability.artifact_provider \
  --db /absolute/path/to/store.sqlite --scope experiment --bridge

python3 -m tools.hcsn.direct_programmed_stem_20261227.r2.knowledge.portability.artifact_provider \
  --db /absolute/path/to/store.sqlite --scope experiment --recover
```

The last two commands read one bounded original wire request from stdin.

## Real deployment qualification

`qualify_artifact_provider.py --mode author` writes an actual parameter artifact,
initializes the process-backed provider, commits three observations using cold
process invocations, exports a real single-scope SQLite backup, and computes a
reference continuation in a separate local copy of that checkpoint. No source
weights are chosen from those observations.

`--mode consume --inputs ... --expected-artifact-identity ...` initializes a fresh
receiving deployment from the published artifact, restores and continues the
actual transferred database, and compares nine-feature Q24 responses and the
exact cost ledger with the author-machine reference. It then proposes and
adopts explicit new prices, records a real resource-profile mismatch, and rolls
back the objective while preserving live physical state and incurred spending.

The same run tests wrong adoption/rollback pins, a stale encoder, a validly
rehashed but inconsistent price/model artifact, original-result recovery after
later generations, unknown and mismatched original requests, missing-database
recovery, and an old adoption retry after rollback. The transcript retains
published identities, source hashes, SQL checkpoints, actual responses and
journal continuity. Cross-machine runs use isolated exact-hash copies of the
frozen v2 dependencies; active v1/v2 runtimes remain untouched.

This stage demonstrates deployment of the authored finite operator, not
natural-language competence, learned dynamics, arbitrary-device arithmetic
portability, or production action authority. Physical/input tensor differences
still cause import rejection. Budget guarantees retain the v2 condition that
future realized costs match the declared action profiles.
