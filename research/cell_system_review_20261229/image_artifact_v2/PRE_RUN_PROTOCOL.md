# Image artifact V2: bounded storage repair protocol

Baseline: d12ee8dcb37b003bf3f100e4e1816e70f17cbf84.
Pre-edit main: 1f512e1bb72564a37a508e0dd18b3516ef8dc5ef.
The image directory has identical Git objects at both commits. Owned new paths were
absent; original 31 publication entries and their manifest are not edited.

The explicit train_image_v2.py copies the frozen training entry and changes only
the reconstruction snapshot save call, source-freeze verification and aggregate
version/provenance. Model, loss, pixels, indices, selection and hyperparameters
remain those of the frozen source. Old train_image.py and qualify_image.py remain
unchanged; checkpoint schema V1 is retained for the unchanged strict qualifier.

image_artifacts_v2.py clones each selected [8,28,28] CPU float32 view before save.
Each field must own exactly 25088 bytes, offset zero and contiguous storage.
A weights_only reload validates the exact four keys, shapes, dtype, finite values
and compact storage. Both values and raw tensor bytes must be identical.

pack_image_v2.py is a real CLI caller of the same serialization path. It reads a
SHA-pinned saved private archive and saved aggregate, verifies original member
hashes and subset, and produces a new private archive plus a V2 receipt. Exactly
two reconstruction members change; subset, checkpoints and reload references
remain byte-identical. Original scientific JSON and exit-1 packaging evidence
remain unmodified. The original 4 MiB cap remains in effect.

The bounded suite uses the exact ROG executable from the historical receipt:
/home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python
Expected Torch: 2.9.1+cpu. No installation, training, inference, full image scoring
or qualification rerun. At most two CPU threads; 120-second process timeout.
Tests reproduce torch.save retaining 256-image storage using the original save
function; validate clone/strict-load/schema/overwrite behavior; compare the V2
training-arm AST to the original except its save call; exercise training --help;
and execute the real compaction CLI once on both actual saved arms, checking
first-eight frozen pixels/index order and every saved tensor byte.

Acceptance: all eight test methods pass; original files retain SHA; each compact
tensor has 25088 storage bytes; each four-field .pt is below 128 KiB; actual new ZIP
is below the unchanged 4 MiB cap. Logs, source payload identity, command, runtime
versions and results are retained under a fresh run label. Failures are retained,
never overwritten. Private image/weight binaries stay on ROG; public evidence
contains only counts, sizes, indices and hashes. This is artifact qualification,
not new model-quality, training, performance or statistical evidence.
