"""Complete raw online evidence admission; no target path or target read API."""
import ast
import copy
import re

from freeze_decisions import HERE, need, read
from .artifact_io import identity, original_path, same_identity
from .data import SELECTION_SHA256
from .online_headers import admit_headers
from .online_record_io import load_online_record
from .online_reconcile import reconcile
from .online_semantics import admit_raw_call
from .tokenizer_evidence import validate_processor, validate_tokenizer

METADATA = ("INPUTS.json", "PLAN.json", "MODEL_MANIFEST.json", "OUTPUTS.json", "RUN_MANIFEST.json",
    "PREDICTIONS_FIXED_BEFORE_SCORING.json", "TOKEN_BYTES.json", "TOKENIZER_ADMISSION.json", "PROCESSOR_PREFLIGHT.json",
    "DECODER_SOURCE_MANIFEST.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json", "DECISIONS.json", "POLICY_RUNS.json")
TOKENIZER_FILES = ("TOKENIZER_ORIGINAL.json", "TOKENIZER_CONFIG_ORIGINAL.json")
BUNDLE_FILES = ("INPUTS.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json", "PLAN.json", "cloud_task.py")
MODULE_PATHS = {**{name: "ascii_mask_decoder/" + name for name in
    ("mask_fsa.py", "tokenizer_admission.py", "transformers_adapter.py", "processor_preflight.py", "token_evidence.py")},
    "uncertainty_observation.py": "constrained_controller/uncertainty_observation.py",
    "constrained_controller/uncertainty_observation.py": "constrained_controller/uncertainty_observation.py",
    "constrained_controller/inference.py": "constrained_controller/inference.py",
    **{name: "constrained_online_v1/" + name for name in ("online_artifact_store.py", "online_contract.py", "online_flow.py")}}


def load_originals(root):
    manifest, manifest_id = read(root / "ORIGINAL_ARTIFACT_MANIFEST.json")
    files = {entry["name"]: entry for entry in manifest["files"]}
    fixed = {*METADATA, *TOKENIZER_FILES, "dependencies.log"}
    need(len(files) == len(manifest["files"]) and fixed <= set(files)
         and all(name in fixed or re.fullmatch(r"RECORD_\d{3}\.json\.gz\.part\d{3}", name) for name in files), "online original artifact roles")
    values, identities = {}, {"original_manifest": manifest_id}
    for name in sorted(fixed):
        path = original_path(root, name)
        identities[name] = identity(path)
        same_identity(identities[name], files[name], "online original " + name)
        if name in METADATA:
            values[name], _ = read(path)
    return values, identities, files


def bind_sources(bundle, values, identities):
    source, identities["source_manifest"] = read(bundle / "SOURCE_MANIFEST.json")
    need(source["schema"] == "hepta.ndu.frozen-constrained-online-source.v1"
         and source["model_calls"] == 0 and source["scoring_targets_read"] is False, "online source bundle schema/scope")
    files = {entry["path"]: entry for entry in source["files"]}
    need(len(files) == len(source["files"]) and set(files) == set(BUNDLE_FILES), "online frozen bundle roles")
    for name in BUNDLE_FILES:
        same_identity(identity(original_path(bundle, name)), files[name], "online frozen bundle " + name)
        if name != "cloud_task.py":
            same_identity(identities[name], files[name], "runtime/frozen " + name)
    directory = HERE / "constrained_online_v1"
    catalog, identities["source_catalog"] = read(directory / "SOURCE_MANIFEST.json")
    need(catalog["schema"] == "hepta.ndu.constrained-online-source-catalog.v1"
         and catalog["executed"] is False and catalog["fitted_weights_bound"] is False
         and catalog["scoring_targets_read"] is False, "target-free pre-binding source catalog")
    same_identity(identities["source_catalog"], source["source_catalog"], "frozen online source catalog")
    same_identity(identities["source_catalog"], values["PLAN.json"]["frozen_source_manifest"], "online plan source catalog")
    catalog_files = {entry["path"]: entry for entry in catalog["files"]}
    needed = {"INPUTS.json", "PLAN_TEMPLATE.json", "run_cloud.py", "bundle.py", "online_contract.py", "online_flow.py", "online_artifact_store.py"}
    need(len(catalog_files) == len(catalog["files"]) and needed <= set(catalog_files), "online source catalog coverage")
    for name, expected in catalog_files.items():
        same_identity(identity(original_path(directory, name)), expected, "online source " + name)
    dependencies = source["bundled_dependencies"]
    need(len(dependencies) == len(MODULE_PATHS) and {entry["name"] for entry in dependencies} == set(MODULE_PATHS), "eleven online source modules")
    need(dependencies == catalog["bundled_dependencies"] == values["DECODER_SOURCE_MANIFEST.json"]["files"]
         == values["PLAN.json"]["decoder_module_identities"], "complete online module identity agreement")
    for entry in dependencies:
        path = HERE / MODULE_PATHS[entry["name"]]
        need(entry["source_path"] == str(path.relative_to(HERE.parents[2])), "online module source role")
        same_identity(identity(path), entry, "online module " + entry["name"])
    template, _ = read(directory / "PLAN_TEMPLATE.json")
    expected_plan = copy.deepcopy(template)
    expected_plan["frozen_artifacts"] = {name: {key: identities[name][key] for key in ("bytes", "sha256")} for name in BUNDLE_FILES[:3]}
    expected_plan["frozen_source_manifest"] = source["source_catalog"]
    expected_plan["decoder_module_identities"] = dependencies
    expected_plan["controller"]["weight_binding"] = "Frozen fitted primary gate and pre-test marker; no online parameter selection"
    need(values["PLAN.json"] == expected_plan, "binding changes only predeclared gate/source identities")
    literals = {}
    for node in ast.parse((bundle / "cloud_task.py").read_bytes()).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            need(node.targets[0].id not in literals, "distinct bundled literal assignments")
            literals[node.targets[0].id] = value
    originals = {name: (bundle / name).read_bytes().decode("utf-8") for name in BUNDLE_FILES[:-1]}
    modules = {entry["name"]: (HERE / MODULE_PATHS[entry["name"]]).read_bytes().decode("utf-8") for entry in dependencies}
    need(literals["SOURCE_ORIGINALS"] == originals and literals["DECODER_SOURCES"] == modules
         and literals["DECODER_SOURCE_IDENTITIES"] == dependencies, "cloud carries exact frozen originals/modules")
    need(literals["SOURCE"].encode() == (directory / "run_cloud.py").read_bytes()
         and literals["SOURCE_SHA256"] == catalog_files["run_cloud.py"]["sha256"], "cloud embeds exact executed source")
    return catalog_files["run_cloud.py"]["sha256"]


def load_evidence(root, bundle, selection_path):
    values, identities, files = load_originals(root)
    source_sha = bind_sources(bundle, values, identities)
    selection, identities["selection_manifest"] = read(selection_path)
    need(identities["selection_manifest"]["sha256"] == SELECTION_SHA256, "fixed participant-disjoint selection")
    reference, reference_id = read(HERE / "new_cohort/runtime_v2/selection/actor_inputs/INPUTS_sealed_test.json")
    expected_reference = next(row for row in selection["artifacts"] if row["name"] == "actor_inputs/INPUTS_sealed_test.json")
    same_identity(reference_id, expected_reference, "selected target-free online inputs")
    need(values["INPUTS.json"]["packets"] == [{**packet, "experimental_split": reference["experimental_split"]}
         for packet in reference["packets"]], "online inputs match fixed selection")
    packets = admit_headers(values, identities, source_sha)
    table, contract_sha = validate_tokenizer(root, values, identities)
    validate_processor(values, list(packets.values()))
    entries, attempts = values["OUTPUTS.json"]["records"], values["RUN_MANIFEST.json"]["generation_attempts"]
    need(len(entries) == len(attempts), "online records and physical attempts coverage")
    indexed, used_parts, replays = {}, set(), []
    for entry, attempt in zip(entries, attempts):
        row = load_online_record(root, entry, files)
        ordinal = row["record_ordinal"]
        need(ordinal not in indexed and attempt["record_ordinal"] == ordinal, "distinct ordered online record identities")
        initial_ordinal = 2*row["slot"]
        prior = None if row["action"] == "initial" else indexed[initial_ordinal]["raw_text"]
        compact, replay = admit_raw_call(packets[row["packet_index"]], row, attempt, entry,
            table, identities["TOKEN_BYTES.json"]["sha256"], contract_sha, prior)
        indexed[ordinal] = compact
        replays.append({"record_ordinal": ordinal, "packet_index": row["packet_index"], "policy": row["policy"], **replay})
        parts = {part["name"] for part in entry["record_artifact"]["parts"]}
        need(used_parts.isdisjoint(parts), "distinct online original parts")
        used_parts.update(parts)
        del row
    need(used_parts == {name for name in files if name.startswith("RECORD_")}, "all original online parts accounted")
    admitted = reconcile(values, indexed, entries, identities["ONLINE_GATE.json"]["sha256"])
    admitted["per_record_replay"] = replays
    admitted["token_table_entries"] = len(table)
    admitted["sealed_targets_read"] = False
    return admitted, selection, identities
