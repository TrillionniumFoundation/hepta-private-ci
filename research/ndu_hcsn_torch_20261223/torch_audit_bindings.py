"""Pinned input/checkpoint/source binding without importing any scientific module."""
from types import SimpleNamespace
import json
import math

from torch_audit_io import Archive, array, close_number, exact, identity, npz, require, sha

CLOSURE = "16cbaa844f3f0e5dbcca39dd37b18a9a4be598e2a7703fa8813b9ef6d86eafb5"
PROTOCOL = "8da19fd650166623fd74f9fd8b9c6252894d462c34be46836be282391a246ffd"
VJP_CLOSURE = "77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e"
SEEDS = (1103, 2207, 3301)
ARMS = ("phase_fixed", "phase_trainable")
MODELS = tuple((seed, arm, 4) for seed in SEEDS for arm in ARMS)
BODY = {"U_0": (4, 1), "bias_0": (4,), "U_1": (4, 4), "bias_1": (4,)}
ACTIVE = ("bias_0", "U_1", "bias_1")
WEIGHTS = {"encoder.0.weight": (32, 128), "encoder.0.bias": (32,),
    "encoder.2.weight": (16, 32), "encoder.2.bias": (16,),
    "text_head.weight": (10, 16), "text_head.bias": (10,),
    "image_head.weight": (64, 16), "image_head.bias": (64,)}
PARENT = {"bridge.py": "83af33e9b6bab95ea561d251c76ac47d0a5553f47ee8a477f52550df657c0e60",
    "source_loader.py": "45596f5fd6f026bc526d81472cdf2b42a51ffc75196f773030be8e6857a09be8",
    "SOURCE_MANIFEST.json": "edfb67fc7b4cf6bda9b4e30ed5688f732ddafd87e7d12c00e021329431a2ac98"}
ARCHIVES = {"training": (4002316, "f369c7e1c82fbb8168579fc35c79149ca24704c7b5c7a4d6997004027957f87f"),
    "original": (9221712, "fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264")}


def fingerprint(value):
    header = json.dumps(dict(dtype=value.dtype, shape=list(value.shape)), sort_keys=True,
                        separators=(",", ":")).encode()+b"\n"
    return sha(header+value.raw)


def load(archive, training_raw, original_raw, prerequisite_sha):
    closure_raw = archive.read("execution_source/SOURCE_CLOSURE.json")
    require(sha(closure_raw) == CLOSURE, "Exact reviewed Torch source closure")
    closure = archive.json("execution_source/SOURCE_CLOSURE.json")["files"]
    require(len(closure) == 22, "All twenty-two science sources")
    expected_members = {"execution_source/"+name for name in closure} | {"execution_source/SOURCE_CLOSURE.json"}
    require({n for n in archive.names if n.startswith("execution_source/")} == expected_members,
            "Exact archived source member set")
    for name, wanted in closure.items():
        require(identity(archive.read("execution_source/"+name)) == wanted, "Archived source identity: "+name)
    protocol_raw = archive.read("execution_source/ndu_hcsn_torch_20261223/TORCH_QUALIFICATION_PROTOCOL.json")
    require(sha(protocol_raw) == PROTOCOL, "Original Torch protocol")
    forward = archive.json("execution_source/ndu_hcsn_vectorized_20261223/QUALIFICATION_PROTOCOL.json")
    executions = archive.json("EXECUTION_INPUTS.json")
    require(executions["sources"] == closure and executions["source_manifest"] == identity(closure_raw),
            "Execution source identity differs")
    supplied = {"training": training_raw, "original": original_raw}
    decoded, manifests = {}, {}
    for name, raw in supplied.items():
        expected = dict(zip(("bytes", "sha256"), ARCHIVES[name]))
        require(identity(raw) == expected and executions["archives"][name] == expected, "Original archive identity")
        decoded[name] = Archive(raw)
        manifests[name] = decoded[name].manifest(wrapped=True)
    prerequisite = archive.read("VJP_PREREQUISITE.json")
    receipt = archive.json("VJP_PREREQUISITE.json")
    require(sha(prerequisite) == prerequisite_sha
            and receipt.get("schema") == "hepta.ndu.hcsn-vjp.independent-artifact-audit.v1"
            and receipt.get("passed") is True and receipt.get("independent_numeric_passed") is True
            and receipt.get("source_manifest_sha256") == VJP_CLOSURE,
            "Exact approved independently passed VJP prerequisite")
    recorded = executions["independent_vjp"]
    require(recorded["sha256"] == prerequisite_sha and recorded["bytes"] == len(prerequisite)
            and recorded["passed"] is True, "VJP prerequisite execution identity")
    observed = archive.json("MODEL_INPUT_IDENTITIES.json")
    original = observed["source_input"]
    source_identities = {}
    for name, wanted in PARENT.items():
        raw = decoded["training"].read("source/"+name)
        require(sha(raw) == wanted and raw == archive.read("reference_inputs/parent_source/"+name),
                "Unchanged parent source: "+name)
        source_identities["parent/"+name] = identity(raw)
    for name, wanted in forward["reference_sha256"].items():
        raw = decoded["training"].read("reference/"+name)
        require(sha(raw) == wanted and raw == archive.read("reference_inputs/reference/"+name),
                "Unchanged physical source: "+name)
        source_identities["reference/"+name] = identity(raw)
    train_member = "old_bundle/data/train.npz"
    train = npz(decoded["original"].read(train_member), selected=("x", "id"))
    x, ids = train["x"].cast("<f8"), train["id"]
    require(x.shape == (1078, 128) and x.finite and ids.shape == (1078,)
            and ids.dtype[1] in ("i", "u"), "Original training input layout")
    x128, ids128 = x.prefix(128), ids.prefix(128)
    checkpoint_identities, models = {}, {}
    fingerprints = dict(x=fingerprint(x128), id=fingerprint(ids128))
    for seed in SEEDS:
        for arm in ARMS:
            for epoch in (0, 4):
                name = f"training_outputs/models/seed_{seed}/{arm}/epoch_{epoch}.npz"
                arrays = npz(decoded["training"].read(name))
                require(set(arrays) == set(WEIGHTS) | {"body/"+n for n in BODY}, "Checkpoint field set")
                weights, body = {}, {}
                for field, shape in WEIGHTS.items():
                    value = arrays[field].cast("<f8")
                    require(value.shape == shape and value.finite, "Checkpoint weight layout")
                    weights[field] = value
                for field, shape in BODY.items():
                    value = arrays["body/"+field].cast("<f8")
                    require(value.shape == shape and value.finite, "Checkpoint body layout")
                    bound = 0 if field == "U_0" else 1 if field == "U_1" else 4
                    require(all(abs(v) <= bound for v in value.values), "Checkpoint body domain")
                    body[field] = value
                key = (seed, arm, epoch)
                models[key] = (weights, body)
                checkpoint_identities[name] = manifests["training"][name]
                for kind, values in (("weights", weights), ("body", body)):
                    for field, value in values.items():
                        fingerprints["/".join(map(str, key))+"/"+kind+"/"+field] = fingerprint(value)
    for seed in SEEDS:
        for left, right in zip(models[seed, "phase_fixed", 0], models[seed, "phase_trainable", 0]):
            for name in left:
                exact(left[name], right[name], "Initial fixed/trainable checkpoint identity")
    require(original["sources"] == source_identities and original["checkpoints"] == checkpoint_identities
            and original["train_member"] == manifests["original"][train_member]
            and original["decoded_data_keys"] == ["x", "id"]
            and original["selected_ids"] == list(ids128.values), "Original loader identity")
    require(original["training_archive_sha256"] == ARCHIVES["training"][1]
            and original["original_archive_sha256"] == ARCHIVES["original"][1]
            and original["protocol_sha256"] == forward_protocol_sha(archive), "Loader protocol/archive pins")
    require(observed["selected_model_keys"] == [list(k) for k in MODELS]
            and observed["selected_original_train_ids"] == list(ids.prefix(8).values)
            and observed["decoded_dataset_keys"] == ["x", "id"]
            and observed["no_labels_targets_validation_or_test_decoded"] is True,
            "Selected model and training prefixes")
    invariant = archive.json("IMMUTABILITY.json")
    require(invariant["before"] == invariant["after"], "Recorded input/physics invariant")
    require(invariant["before"]["input_models"] == fingerprints, "Independent checkpoint/input fingerprints")
    before = invariant["before"]
    require(before["scalar_physics"] == before["candidate_physics"] == before["captured_candidate_physics"],
            "Recorded common physical profile")
    require(all(v is True for v in invariant["gates"].values()), "Recorded invariant gate")
    return SimpleNamespace(models=models, x=x, ids=ids, closure=closure,
        fingerprints=fingerprints, inputs=executions, model_input=observed, forward=forward,
        prerequisite_sha256=prerequisite_sha, source_manifest_sha256=CLOSURE)


def forward_protocol_sha(archive):
    return sha(archive.read("execution_source/ndu_hcsn_vectorized_20261223/QUALIFICATION_PROTOCOL.json"))


def body_for(context, model, dtype):
    storage = "<f8" if dtype == "float64" else "<f4"
    return {name: value.cast(storage).cast("<f8") for name, value in context.models[model][1].items()}


def check_base(context, values, model, n, dtype, hidden_name="hidden", body_prefix="body_"):
    exact(values["x"], context.x.prefix(n), "Original observed input prefix")
    exact(values["original_id"], context.ids.prefix(n), "Original image IDs")
    body = body_for(context, model, dtype)
    for name, value in body.items():
        exact(values[body_prefix+name], value, "Actual represented checkpoint body: "+name)
    z, hidden = values["preactivation"], values[hidden_name]
    require(z.shape == (n, 16) and z.dtype == "<f8" and z.finite, "Saved encoder preactivation")
    storage = "<f8" if dtype == "float64" else "<f4"
    require(hidden.shape == z.shape and hidden.dtype == storage and hidden.finite, "Actual hidden storage")
    wanted = array(storage, z.shape, (math.tanh(v) for v in z.values))
    from torch_audit_io import compare
    require(compare({"hidden": wanted}, {"hidden": hidden}, dtype)["passed"], "Retained tanh/storage relation")
    return body
