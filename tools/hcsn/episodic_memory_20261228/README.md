# Directly edited episodic memory for the HCSN stem

This research module adds new, mutable-by-revision K/V weight memory to the
existing full `direct_stem_20261227` models. It analytically replaces the actual
MEM head and adds a 32-coordinate readout. Construction uses NumPy on CPU;
Torch and GPU are used later to load and evaluate the complete model.

The implemented task is exact typed numeric memory. The Hepta seed contains
eleven source-pinned Cell role facts and an explicitly designed family mapping.
It does not provide a natural-language encoder or implement the eleven roles'
skills. The complete research findings and actual scale results are in
`research/hcsn_stem_20261228/REPORT_ZH.md` and `RESULTS_SUMMARY.json`.

## What is stored and edited

- `MemoryBank.K` and `.V` are immutable F32 arrays with 32 columns and at most
  4,096 rows. New keys can be inserted after parent model construction.
- `put` and `revoke` create a new generation, enforce expected generation and
  digest, and preserve other rows. Revocation zeros the actual V row.
- Query requires exact key equality, scope, current source revision/digest and
  valid lifetime. Conflict, stale, expired, revoked and missing keys return no
  value. Memory snapshots use JSON and non-pickled NPZ.
- `compile_patch` constructs `W = (8/sqrt(D)) * C[:, :32].T`, where `C` is the
  parent's orthogonal DCT basis. The first four rows replace `heads.MEM.weight`;
  all 32 rows are an actual new Linear weight tensor. Before-images and parent
  manifest identity are checked before CPU assignment.
- `MemoryStem` consumes retrieved values using a new `value32` event profile.
  It carries bank, generation, scope, source frontier, model, patch and query
  backend identity in its recurrent state. An identity change requires reset.
  Only consumed records contribute to state expiry. A rejected batch does not
  advance the stem.

The existing parent weights remain in their original files. The new artifact
is an explicit parent reference plus patch plus memory bank, not a second copy
of several gigabytes of unchanged arrays.

## Reproduce CPU construction

Python 3 and NumPy are required. The committed parent construction source is
part of the checkpoint identity; use the repository sources unchanged.

If the existing parent artifacts are unavailable, construct them explicitly:

```bash
python -m tools.hcsn.direct_stem_20261227.program --preset smoke --output /path/models/smoke
python -m tools.hcsn.direct_stem_20261227.program --preset 0.1B --output /path/models/0.1B
python -m tools.hcsn.direct_stem_20261227.program --preset 0.5B --output /path/models/0.5B
python -m tools.hcsn.direct_stem_20261227.program --preset 1B --output /path/models/1B
```

Every output path must be new. Creating the parents writes approximately
6.4 GB of actual F32 weights in total; reuse verified existing artifacts when
available. This campaign reused the already constructed parent artifacts.

Build the new bank and four readout patches without importing Torch:

```bash
python -m tools.hcsn.episodic_memory_20261228.prepare \
  --parent /path/models --output /path/prepared \
  --presets smoke 0.1B 0.5B 1B
```

Build the actual Hepta role knowledge from the exact Git source:

```bash
python -m tools.hcsn.episodic_memory_20261228.hepta_seed \
  --source codex-rs/hepta-types/src/cell_role.rs \
  --output /path/hepta_roles
```

The expected original is commit
`a09f6a410113eea200c5d4651d1c61d8dc7e0fea`, Git blob
`b199071fc551314263d1904c537c83bae3e5084b`, SHA-256
`2f9378c1211a14c4f52aee8944374d27f7231ef77e4f7de35500dcc5ba594ae6`.
Do not normalize whitespace or append a newline to this input.

## Evaluate the complete models

Use an installed Torch build appropriate for the target GPU. Both CUDA and
ROCm Torch expose the tested GPU path as `cuda`. No optimizer or backward pass
is used. The recorded environment was Python 3.14.4, Torch
2.13.0+rocm7.14.0 and AMD Radeon 890M on Pocket4.

```bash
python -m unittest \
  tools.hcsn.episodic_memory_20261228.test_memory \
  tools.hcsn.episodic_memory_20261228.test_adapter -v

python -m tools.hcsn.episodic_memory_20261228.qualify_matrix \
  --parent /path/models --prepared /path/prepared \
  --output /path/scale_results --device cuda
```

The matrix runs a smoke gate, then each large preset and a separate-process
cold reload. It stops at a failure and never retries automatically. Reports
and raw returns retain the actual outcomes, including failure details.

The HIA role evaluation is separate:

```bash
python -m tools.hcsn.episodic_memory_20261228.qualify_hepta \
  --parent /path/models --prepared /path/prepared \
  --seed /path/hepta_roles --preset 0.1B \
  --output /path/role_results/0.1B --device cuda
```

Repeat with presets `0.5B` and `1B` and new output paths. The supplied native
artifact requires Linux x86-64. HIA selects the actual V row; Python validates
provenance/lifecycle and performs the exact Q24-to-F32 bridge. The dense stem
forward runs in Torch. Each native call has a retained request and return.

## Evidence and interpretation

All three scales passed 15 main checks, 10 cold-reload checks and nine HIA/role
checks. Role recall was 11/11 per scale; each role run made 132 native calls.
Cold reload and Python/HIA GPU paths were bitwise equal on their respective
recorded tests. This is not a guarantee of bitwise identity on other hardware.

The 0.20 readout threshold was frozen before evaluation. It is an empirical
F32 acceptance threshold; the separate ideal real-arithmetic bound is
`0.03 * sqrt(layers)`. Actual observed errors were around 0.00013–0.00015.

For exact memory, the compact baseline had zero error and the dense residual
ablation improved reconstruction error. These tests do not establish a dense
body quality advantage or a scale advantage. All matrices being called is an
execution-coverage result, not proof that every parameter provides useful
knowledge.

Source v1's inference-tensor failure, the independent expiry bug, and source
v3's extra-newline provenance failure are retained with their fixes. The last
failure correctly refused a nonidentical source capture before GPU execution.

Native owner admission, ordinary Agentd invocation, full large-model HIA
execution, general multimodal representation and RSI remain separate work.
No production activation is performed by these commands.
