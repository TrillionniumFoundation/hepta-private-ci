"""Create-only C4 export hunks against exact final C1/2 files; no live tree edits."""
from pathlib import Path
import hashlib
import json

root = Path(__file__).resolve().parent
basis = root / "hook-basis"
source = root / "source"
pins = json.loads((basis / "SOURCE_PINS.json").read_text())
for pin in pins:
    data = (basis / pin["path"]).read_bytes()
    if len(data) != pin["size"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise RuntimeError(f"wrong base: {pin['path']}")

restore = ["RidgeReadoutRestoreFilesV3", "RestoredSharedRidgeReadoutV3",
    "SharedRidgeReadoutRestoreIdentityV3", "SharedRidgeReadoutRestoreRecordV3",
    "decode_shared_ridge_readout_restore_v3", "encode_shared_ridge_readout_restore_v3",
    "read_shared_ridge_readout_restore_v3", "write_shared_ridge_readout_restore_v3"]
native = ["CellRidgeReadoutArtifactOutcomeV3", "CellRidgeReadoutArtifactPinV3",
    "CellRidgeReadoutArtifactV3", "CellRidgeReadoutProvenanceV3", "LoadedCellRidgeReadoutArtifactV3",
    "load_cell_ridge_readout_artifact_v3", "publish_cell_ridge_readout_artifact_v3"]
fit = ["RidgeReadoutFitBindingV1", "RidgeReadoutFitBudgetV1", "RidgeReadoutFitCostV1",
    "RidgeReadoutFitErrorV1", "RidgeReadoutFittedCandidateV1"]
publication = ["RidgeReadoutPublicationErrorV3", "SharedRidgeReadoutBuildOutcomeV3", "SharedRidgeReadoutCandidateV3"]

def exports(module, names):
    return "".join(f"pub use {module}::{name};\n" for name in names)

def create(relative, edits):
    text = (basis / relative).read_text()
    for before, after in edits:
        if text.count(before) != 1:
            raise RuntimeError(f"nonunique hook in {relative}: {before!r}")
        text = text.replace(before, after)
    path = source / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        stream.write(text)

agentd = "codex-rs/hepta-agentd/src/"
create(agentd + "shared_ridge_descendant_sources.rs", [
    ("/// Historical compilation metadata;", '#[path = "shared_ridge_readout_restore.rs"]\nmod readout_restore;\n'
        + exports("readout_restore", restore) + "\n/// Historical compilation metadata;"),
    ("/// Any failed revalidation closes it. No production fitting entry consumes it.",
     "/// Any failed revalidation closes it. The readout fitter requires its own live slot checks."),
])
create(agentd + "shared_ridge_fixed_anchor_state.rs", [
    ("pub use descendant_sources::PreparedDescendantRidgeInputV2;\n",
     "pub use descendant_sources::PreparedDescendantRidgeInputV2;\n" + exports("descendant_sources", restore)),
])
create(agentd + "shared_ridge_continuation_sources.rs", [
    ("pub use fixed_anchor::PreparedDescendantRidgeInputV2;\n",
     "pub use fixed_anchor::PreparedDescendantRidgeInputV2;\n" + exports("fixed_anchor", restore)),
])
create(agentd + "shared_ridge_readout.rs", [
    ("mod types;\n", "mod types;\n" + '#[path = "shared_ridge_readout_fit.rs"]\nmod fit;\n'
     + '#[path = "shared_ridge_readout_publication.rs"]\nmod publication;\n'
     + '#[path = "shared_ridge_readout_cold.rs"]\nmod cold;\n'
     + exports("fit", fit) + exports("publication", publication)
     + exports("cold", ["LoadedSharedRidgeReadoutCandidateV3"])),
    ("/// head, not a manifest-only token. No g3 fit/publish/adopt entry exists here.",
     "/// head, not a manifest-only token. Private fitting and publication modules\n"
     "/// preserve current source checks; publication alone never installs g3."),
])
create(agentd + "lib.rs", [
    ("pub use shared_ridge_continuation_sources::SharedRidgeSourceBatchV2;\n",
     "pub use shared_ridge_continuation_sources::SharedRidgeSourceBatchV2;\n" + exports("shared_ridge_continuation_sources", restore)),
    ("pub use shared_ridge_readout::RidgeReadoutVersionV1;\n",
     "pub use shared_ridge_readout::RidgeReadoutVersionV1;\n" + exports("shared_ridge_readout", fit + publication + ["LoadedSharedRidgeReadoutCandidateV3"])),
])
intel = "codex-rs/hepta-intelligence/src/"
create(intel + "cell_ridge_artifact.rs", [("mod sources;\n", "mod sources;\n"
    + '#[path = "cell_ridge_readout_artifact_v3.rs"]\nmod readout_v3;\n' + exports("readout_v3", native))])
create(intel + "lib.rs", [("mod cell_ridge_artifact;\n", "mod cell_ridge_artifact;\n" + exports("cell_ridge_artifact", native))])
relative = "codex-rs/hepta-agentd/tests/support/shared_ridge_descendant.rs"
text = (basis / relative).read_text()
with (source / relative).open("x") as stream:
    stream.write(text + '\n#[path = "shared_ridge_readout_artifact_v3.rs"]\nmod readout_artifact_v3;\n')
print("created eight hook files against final C1/2 tree 45caf5b958603099b5e0ed19745fa2d8d1c53647")
