# Frozen research source snapshots

Nineteen expanded research source and historical transport trees are represented by `INDEX.json` so their repeated repository prefixes do not create non-portable checkout paths. A twentieth snapshot retains the complete ten-file layout of a frozen experiment bundle: its unchanged ZIP remains in the checkout while nine identical expanded siblings are restored on demand. Two later source trees add 74 files from the shared-capture and global-training publications. The index covers 726 recoverable files; 725 expanded copies were removed. Every original file remains available in its pinned Git commit.

The v2 index pins a separate exact source commit for each snapshot, together with its original prefix, complete Git tree, every file object, file mode, byte count and SHA256. This allows later publications to be indexed after earlier expanded trees have been retired, without rebinding any historical source. The reader continues to support original v1 indexes; v2 rejects ambiguous global commit pins. Export verifies the entire tree and every byte before creating a new directory. It does not execute scientific code, alter the checkout, overwrite an existing destination or report an experiment as rerun.

## Verify and restore

From the repository root:

```bash
python3 scripts/hepta_research_snapshots.py verify --fetch
python3 scripts/hepta_research_snapshots.py export \
  --snapshot completion-ndu-control-v1 \
  --destination /tmp/hepta-completion --fetch
```

Create the destination parent first. On Windows, use a short parent such as `C:/hs` and a nonexistent child. The tool enforces a 240 UTF-16 code unit absolute export-path budget. `--fetch` obtains only the distinct exact commits required by the selected snapshots from `origin` when objects are absent, including in a shallow clone. Without it, missing history fails with the pinned commit and recovery instruction. It never changes the checked-out branch.

The export contains the original contents **inside** `source_prefix`. For repository-shaped snapshots, its directory is the frozen repository root. `content-ndu-gradient-v1` also includes transport metadata: its runtime repository is the `science_repo` child. `native-joint-local-fallback` restores the experiment bundle directory rather than a repository root. Source paths in retained publication manifests and freeze records continue to describe their original layout; map their indexed prefix to the export directory. Original result, receipt, manifest and checker bytes remain unchanged. Private inputs and qualified binaries are not supplied by a source export.

For checkers that read an original public bundle, restore this source tree at the bundle’s `sources` location (or its documented science-root prefix) and retain the original result layout. The original checker still validates every pinned identity; the snapshot export does not skip or substitute that verification.

## Inventory

| Snapshot                            | Files |   Bytes | Original source prefix                                                                                                                           |
| ----------------------------------- | ----: | ------: | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| `baseline-preserving-memory-v1`     |    12 |   68611 | `experiments/multimodal_output_portfolio/baseline_preserving_memory_20261229/source_history/v1/science_repo`                                     |
| `completion-ndu-control-v1`         |    32 |  243324 | `research/ndu_portfolio_continuation_20261229/natural_inputs/completion_ndu_control_v1/science_repo`                                             |
| `content-ndu-gradient-v1`           |    31 |  386601 | `research/ndu_portfolio_continuation_20261229/natural_inputs/content_ndu_gradient_v1/frozen_repo`                                                |
| `durable-real-forward-v1`           |    36 |  236750 | `research/ndu_portfolio_continuation_20261229/natural_inputs/durable_real_forward_v1/frozen_repo`                                                |
| `forward-process-interface-v1`      |    18 |  133256 | `research/ndu_portfolio_continuation_20261229/natural_inputs/forward_process_interface_v1/actual_rog_v1/source/science_repo`                     |
| `four-modal-baseline-setup-v1`      |    96 |  738206 | `research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_baseline_setup_v1/frozen_repo`                                           |
| `four-modal-joint-v1`               |    48 |  351683 | `research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_joint_v1/actual_colab_v1/sources`                                        |
| `four-modal-ndu-joint-v1`           |    72 |  542945 | `research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_joint_v1/frozen_repo`                                                |
| `four-modal-ndu-tail-calls4-v1`     |    72 |  549261 | `research/ndu_portfolio_continuation_20261229/natural_inputs/four_modal_ndu_tail_calls4_v1/frozen_repo`                                          |
| `global-law-gradient-v1`            |    22 |  159869 | `research/ndu_portfolio_continuation_20261229/natural_inputs/global_law_gradient_v1/sources/science_repo`                                        |
| `global-ndu-training-round-v1`     |    33 |  201926 | `research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/sources/science_repo`                                  |
| `holding-deployment-v1`             |    43 |  288592 | `research/ndu_portfolio_continuation_20261229/natural_inputs/holding_deployment_v1/frozen_repo`                                                  |
| `initial-state-content-v1`          |    24 |  206273 | `research/ndu_portfolio_continuation_20261229/natural_inputs/initial_state_content_qualification_v1/sources/science_repo`                        |
| `joint-real-forward-v1`             |    41 |  267678 | `research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1/frozen_repo`                                                  |
| `joint-real-forward-v1-history-v1`  |     5 |   33749 | `research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1/history/science_v1`                                           |
| `native-joint-local-fallback`       |    10 | 7218194 | `experiments/multimodal_output_portfolio/native_joint_20261223/cloud/local_fallback`                                                             |
| `persistent-context-transport-v1`   |    16 |  127139 | `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v1` |
| `persistent-context-transport-v2`   |    10 |   96136 | `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/history/persistent_context_transport_source_v2` |
| `persistent-context-v1`             |    21 |  165942 | `research/ndu_portfolio_continuation_20261229/natural_inputs/persistent_context_qualification_v1/sources/science_repo`                           |
| `shared-capture-joint-v1`          |    41 |  310247 | `research/ndu_portfolio_continuation_20261229/natural_inputs/shared_capture_joint_v1/sources/science_repo`                                       |
| `video-forward-owner-v1`            |    39 |  278376 | `research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/frozen_repo`                                                 |
| `video-forward-owner-v1-history-v1` |     4 |   34040 | `research/ndu_portfolio_continuation_20261229/natural_inputs/video_forward_owner_v1/history/science_v1`                                          |

The original twenty entries retain source commit `d6cd52edc8140b7d54de74b2f796982d32b30583`. The prior 16 trees are byte-identical to the inventory pinned at `2b59076f64d65e5068fddbbae5590b07c517368f`. Four newly published source and historical transport trees were added after complete export and byte/mode readback. The native-joint snapshot retains its original ZIP and all ten original indexed members; its nine removed expanded siblings passed the original checker in an isolated replay.

The two `persistent-context-transport` snapshots restore historical transport directories, rather than a runtime repository root. The adjacent `SOURCE_RESTORE.md` files describe the original prefix mapping.

`global-ndu-training-round-v1` and `shared-capture-joint-v1` pin source commit `82655405824dbd8bd56d55fd86ae0d11ae35d849`. Their 33 and 41 files are exact `sources/science_repo` trees, with maximum exported relative path lengths of 151 and 126 UTF-16 code units. These later rows do not rebind any of the original twenty entries. Their adjacent `SOURCE_RESTORE.md` files identify the entrypoints and source/public-member mappings. Original publication README, manifest, freeze, auditor, transport and result bytes remain unchanged.

## Recover public archive member layouts

For either of the two later publications, first export its source snapshot as above. The following read-only-input procedure restores the public member directory described by the unchanged `PUBLICATION_MANIFEST_V1.json`. Set the three paths in the invocation; the example is for global training. Run it from the repository root, with a new short destination outside the checkout. For shared capture, use its publication directory and `shared-capture-joint-v1` export instead.

```bash
python3 - \
  research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1 \
  /tmp/hs49-gt /tmp/hs49-gt-public <<'PY'
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, "scripts")
from hepta_research_snapshots import export, relative_path

repo = Path.cwd()
publication, source, destination = map(Path, sys.argv[1:])
manifest = json.loads((publication / "PUBLICATION_MANIFEST_V1.json").read_bytes())
prefix = manifest["canonical_prefix"] + "/sources/science_repo/"
payloads = []
for member, row in sorted(manifest["public_archive_member_map"].items()):
    member = relative_path(member)
    original = relative_path(row["relative_path"])
    path = source / original[len(prefix):] if original.startswith(prefix) else repo / original
    data = path.read_bytes()
    if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("public member identity mismatch: " + member)
    payloads.append((member, "100644", data))
export(repo, destination, payloads)
print(json.dumps({"restored_public_members": len(payloads), "destination": str(destination)}))
PY
```

This preserves all 95 global-training or 93 shared-capture public member bytes at their original member paths. It uses the same non-overwrite, outside-checkout and UTF-16 destination checks as source export. The files in these two pinned publications have mode `100644`. The original ZIP container headers/compression are not reconstructed; its recorded archive hash is not a hash of this directory.

The frozen transport builders use original absolute source-location bindings. The original independent auditors additionally require external execution directories, original archives, private inputs or weights, and exact bound identities. Those requirements remain in force. The public-byte procedure neither runs their scientific imports nor changes a full audit into a successful partial audit.

## Checkout regression gate

`python3 scripts/hepta_research_snapshots.py check-paths` enforces a 180 UTF-16 code unit repository-relative path budget. The repository-integrity workflow runs this check together with snapshot identity verification and tests using real temporary Git histories, including shallow-clone recovery. New frozen publications should reference fixed source identities and use short export roots instead of reintroducing nested copies.

Only these indexed expanded copies were retired. The native-joint archive retains every source and result byte at its original location, with the complete former expanded layout available through export. Other results, failed-run history, protocols, private-input provenance and evidence retain their existing locations. This organization change preserves reproducibility; it does not claim those research stages are complete or product-qualified.
