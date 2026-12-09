# Trainable Cell implementation routes

This package implements two trainable producer routes and one shared experimental
owner. It reuses the existing native compatibility-bundle format and the PRED-1
GRU/diagonal recurrence; it does not replace the native daemon's state owner.

| Route | Executed implementation | Local learning | Persistent state |
| --- | --- | --- | --- |
| A: shared semantic features | One registered LLM/VLM feature provider per complete frozen binding, optional frozen domain projection, private linear or low-rank head | MSE or cross-entropy on the private head; returns an immutable candidate | Owner-managed state, view, quota and request receipts |
| B: stateful temporal kernel | GRU by default; simple diagonal SSM control | Original PRED-1 BPTT/Adam on complete episodes; returns independent parameters and optimizer state | Owner/config/weights/episode/cursor-bound hidden state |
| Deterministic components | Exact retrieval, finite rule grammar, numerical algorithms, injected host tool capability | No neural training | Same state owner, replay and recovery interface |

The diagonal SSM is not S4D or Mamba. HCSN is an explicitly unadmitted research
candidate in this producer registry. Its separate formal protocol
belongs to the HCSN branch; the source of truth for this change is the immutable
[5f7f55e0 protocol](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5f7f55e015dde7fab0c174081fef090ff45501de/proposals/localization-v2/formal_protocol.json).
This package does not start or relabel those formal fits.

## Entry points

All components expose `identity`, `initial_state()` and
`step(payload, state, context) -> StepResult`. `CellOwner` supplies the explicit
principal/agent/cell/run partition, retrieval view and budget. `SemanticComponent`
and `TemporalComponent` bind their actual parameters/configuration to a complete
`Bundle`. Deterministic implementations additionally bind their actual corpus,
rules, operation or tool descriptor into their identities.

```python
from hepta_cells.bundle import Bundle
from hepta_cells.lifecycle import Budget, CellOwner, Partition
from hepta_cells.temporal import TemporalConfig, TemporalKernel
from hepta_cells.temporal_component import TemporalComponent

kernel = TemporalKernel("prediction", TemporalConfig(3, 1, 2))
# components is the host's complete frozen CellBundleComponentsV1 mapping.
components.update(base=kernel.kernel_sha256, heads=kernel.heads_sha256,
                  composition=kernel.config.sha256)
bundle = Bundle("artifact:prediction", 1, components)
component = TemporalComponent(kernel, bundle, "run:one")
partition = Partition("principal:one", "agent:one", "prediction", "run:one")
owner = CellOwner("cells.sqlite")
owner.create(partition, component, budget=Budget())  # once, not on every restart
receipt = owner.step(partition, component, "observation:one", {
    "operation": "observe", "cursor": 0, "observation": [1, 0, 1],
})
owner.close()
```

Reopen the existing database to resume. Reuse the exact original request after
acknowledgement loss. A pending request never authorizes another invocation.
Host readback must identify the original outcome and original execution cost;
unknown cost remains unknown. External effects that completed over budget retain
their resulting state and require explicit recovery before subsequent work.

The owner epoch is distinct from the native bundle generation. Local restore or
rollback never refunds spent work or re-executes old requests. Native rollback
still needs a new lineage-bound bundle generation and the native owner's cutover.

## Seven-lineage populations

[`POPULATION.md`](POPULATION.md) describes the frozen `PopulationPlan` and its
integration with this same owner. Supply `population=plan` when creating a new
owner, then create each partition with its specification's exact budgets. The
plan binds all seven responsibilities to implemented component classes and limits
local plasticity to two logical Cells by default, with an explicit maximum of
three. The initial allocation opens MEM private heads and the PRED GRU while
retaining frozen components for the other responsibilities.

Reopening the database without a plan still enforces its retained policy.
Subsequent runs load the current admitted logical-Cell version with independent
state. Candidate adoption checks its frozen local scope and unused committed
observations as well as the existing host qualification. These are experimental
composition and recovery contracts; task competence requires separate evaluation.

## Learning and version adoption

`SharedSemanticPool.train_candidate` trains only the private head. Both factors
of a low-rank head are trainable; the optional domain projection remains frozen.
`TemporalKernel.train_candidate` clones the parent parameters and Adam moments.
It consumes complete past-only episode batches with fresh hidden state, preserving
the parent serving kernel. A new parameter digest rejects the old hidden state.

`bundle.py` produces the exact `CellCompatibilityBundleV1` byte encoding. The
native `validate_cell_local_update_v1` and Python `validate_local_update` enforce
the same declared local-update scope:

- A: heads, or explicitly declared Cell adapter plus heads.
- B: recurrent kernel/base plus heads.
- Encoder, tokenizer, domain adapter, composition, numeric profile, output schema
  and state semantics remain fixed for these local updates.
- The candidate must be the immediate lineage-bound next generation.

The host must obtain the family and trainable scope from its frozen definition;
a candidate cannot supply its own wider policy. These producer-side checks compare
commitments, not arbitrary tensor semantics or authenticated evaluation evidence.
`prepare_cell_local_reset_v1` builds the existing native sealed Reset plan;
publication/readback remains with the existing owner. An explicit host evaluation
callback is required for experimental `CellOwner.adopt`, and omission rejects.

## Costs and serving

The pool batches only compatible base/model/encoder/tokenizer/numeric/domain
bindings. Per-Cell and aggregate input/item/array limits apply before dispatch.
Provider failures retain charged attempts. Shared host arrays are counted once;
private head arrays are counted per Cell. Array bytes are not process RSS or VRAM.
Provider-side allocation and preemptive time limits remain host responsibilities.

Temporal work units are parameter-count proxies for one streamed step, not FLOPs
or energy. Training receipts contain measured local wall/process CPU time,
updates, datasets, parameter identities and failures. Unmeasured energy and peak
RAM/VRAM remain null. Shared-base GPU memory and latency require an actual serving
run; they cannot be inferred from the NumPy unit fixtures.

The optional `MLXLlamaFeatureProvider` supplies a real, frozen Llama hidden-feature
path on Apple Silicon: every transformer layer and final RMSNorm execute, then
the final valid token is pooled. It accepts an independently downloaded, pinned,
checksum-verified local artifact set. The provider serializes access, limits text,
token and batch sizes, and records actual MLX allocator counters separately from
process RSS and host-array accounting. Its MLX memory setting is a guideline, not
a strict operating-system memory limit. Full parameter fingerprints are checked
around each encode, and their cost is retained separately from forward latency.

The historical `qualify_hepta_semantic_serving.py` probe compares four separate Cell requests with one
compatible batch using the same loaded model, then trains four private candidate
heads. It preserves raw features, nonzero logits, candidate arrays, complete
bundles, failures and source identities. This is an optional serving measurement,
not a language-quality evaluation or a comparison against four resident models.
That optional probe is retained in commit
`05d8104df8d5b22d99eac12e418eee88eed13cfd`; it is not shipped in this integration.

## Reproduction

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 qualification/cell_population_integration_20261209_ef27/run_gate.py \
  --output /absolute/new/attempt-directory
```

Use an already provisioned Python >=3.10 / NumPy 2.3.5 environment, matching
`scripts/pyproject.toml` and this package's existing dependency pin. Python 3.12
is the current CI reference, not an exclusive product support limit. The gate
records actual versions and rejects a pinned-dependency mismatch; it never
installs or downloads packages. Explicit `--environment-policy ci-reference`
requires the CI reference environment. Explicit `cross-version-observation`
allows a separately labelled observation without satisfying the pinned gate.
This explicit gate requires all 42 numerical, dependency and population contract
tests to pass. It refuses a used output directory and records the tested source
bytes before invoking the existing CI recorder's bounded executor. The restored population tests
cover real producer adoption, observation consumption, failed transactions,
rollback, stale-run epochs and loading adopted parameters in a fresh process.
They execute bounded numerical models and training; reserve and account for that
work on the designated runtime. These are engineering checks, not independent
task-benefit, native-daemon or RSI qualification. The historical
`qualify_hepta_cells.py` campaign is not included in this integration.

PRED-1 originated at `3959aac6829a345ef674b7901cbdd62316305d89`. The existing
dependency and stable-numerics repairs are retained from
`60f4d38498221be8083edd5e7ab19b8c7fcc8de8`, already integrated in
`3ade4c445f1994baae54ef4988320e32a5e3a98a`. The adjacent integration qualification
directory records current source identities and the historical tests restored
without changing product behavior. `hepta_pred1/SOURCE.json` describes the original
import, not the current post-repair numerical file hashes.

## Independent temporal head width

`TemporalConfig` keeps its original six fields, default initialization and config
digest. Choose `TemporalHeadConfig(..., head_hidden_dim=5)` explicitly when the
tanh head's internal width should differ from the recurrent `hidden_dim`.
Both widths are bounded by 256 at the Temporal layer, with the existing total
parameter budget still enforced. Direct `Model` and `CfCModel` accept the same
keyword-only option; omitting it preserves their original six-argument API and
serialized configuration.

The head width changes `Wh`, `bh` and `Wy`, while recurrent state shape continues
to use `hidden_dim`. A new configuration or head still requires its own bound
state and compatibility bundle; this option does not authorize reusing an old
state identity. `temporal_config_from_dict` decodes legacy or explicit-head
configurations and rejects unknown fields, including during real timed-checkpoint
restore. Explicitly naming a head width equal to the recurrent width still
creates a distinct configuration identity.

`python -B -m unittest hepta_cells.test_head_width -v` adds 12 engineering tests
to the existing 42-case formal CI invocation. They compare exact original 3ade
source constructors/checkpoints, unequal-width numerical gradients and Adam,
and explicit-head restoration in a fresh interpreter. The compressed legacy
source fixture retains original Git blob hashes; it is a partial source
projection, not an invented checkout or a scientific efficacy dataset.
