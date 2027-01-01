# Image artifact V2: frozen source and actual ROG evidence

This explicit V2 fixes torch.save retaining the 256-image backing storage of
four [:8] views. Original d12ee8dcb37b003bf3f100e4e1816e70f17cbf84 sources,
31 publication entries, original manifest, metrics and outer exit 1 remain unchanged.

train_image_v2.py calls save_reconstructions from image_artifacts_v2.py.
Each selected [8,28,28] CPU float32 tensor is cloned into independent contiguous
storage before saving. The real pack_image_v2.py CLI uses the same serialization
path to compact saved artifacts. Model, loss, indices and selection are unchanged.
Both CLIs require --source-freeze-sha256; install the complete source groups first.

Source-freeze SHA-256:
335a9a4f2c6459071ba9e6a665cd8f8c1514044163c878f2166e5f2ae6833fdd

ROG job 1a2c14f040b-49c7-1481d succeeded, exit 0, no timeout.
Actual Python 3.12.3, Torch 2.9.1+cpu, NumPy 2.3.5.
Eight tests passed, zero failures/errors/skips. No training, model forward, full
image evaluation or scientific qualifier rerun. Training entry received --help
and AST checks; the saved-artifact compaction CLI was actually executed.

| Artifact | Original bytes | V2 bytes |
| --- | ---: | ---: |
| HCSN reconstruction .pt | 3213979 | 102557 |
| MLP reconstruction .pt | 3213781 | 102557 |
| Each tensor backing storage | 802816 | 25088 |
| Private ZIP | 4935850 | 1813990 |

Actual eight-image tensor bytes, frozen pixels and indices are unchanged.
The subset, two checkpoints and two reload references are byte-identical.
The unchanged 4 MiB cap passed for this fixed payload; no universal size claim.
New ZIP SHA-256:
f467f51f3c2f46d5d0321fbb8431e6a82fea731f5b268731abb689015399323c

Private output remains on ROG under
/home/qian-qi/hepta-image-artifact-v2-82bfb0d6061d/run1/private/actual_compaction/
Full commands, identities and original logs are in run1/EXECUTION.json,
run1/COMPACTION_RECEIPT.json and the retained stdout/stderr files.

BASELINE_CHECK.json records the c723cb5ca5a3332da5dcca52129198a59507875b
comparison: original image objects unchanged and the new owned path absent.
SOURCE_MANIFEST.json lists exact files and commit groups below 500 added lines.
This README and publication manifest are cloud handoff documents prepared after
the local executor went offline; they do not claim further local writes or tests.
Root owns independent review, final formatting, commits and ref updates.

Publication projection: run1/PROCESS_STATUS.json removes only launch_nonce from the original status and adds explicit projection metadata; it is newly serialized JSON, not byte-identical to the raw status. Raw source SHA-256 21f9cc5e9bad6ecd82d155490caab0c570a3eacb0a84b6322de7f030adff1673 (731 bytes) is retained as provenance, and the original ROG file is unchanged.
