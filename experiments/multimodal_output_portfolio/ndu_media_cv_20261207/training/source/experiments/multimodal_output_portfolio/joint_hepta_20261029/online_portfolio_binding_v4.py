"""Cold admission binds every policy to actual original TRAIN/source identities."""

import json
from pathlib import Path

from .contract import digest
from .fit_online_portfolio_v4 import PARENT_SOURCE_SHA256, PARENT_TRAIN_SHA256, PROTOCOL
from .online_portfolio_policy_v4 import ARMS, OnlinePortfolioPolicyV4
from .portfolio_ridge_v4 import PortfolioRidgeV4, load_portfolio_head
from .sampled_branch_dataset_v3 import ANCESTORS, ANCESTOR_MANIFEST_SHA256
from .sampled_branch_study_v3 import static_schedules
from .sampled_branch_worker_v3 import _sha, load_sampled_ancestor


PARENT_COMPLETION_SHA256 = "e92ccde15b62c854fbe68506cabd3a4165c743925e3ed831a580fe713d462451"


def validate_registered_head(head, arm, *, width, parent_q5_receipt=None):
    count = 41 if arm == "initial_public_q41" else 5
    if (type(head) is not PortfolioRidgeV4 or head.outputs != count or head.feature_width != width
            or head.ridge != .001 or head.training_rows != (32 if count == 41 else 128)):
        raise ValueError("The formal head dimensions, training population or fixed ridge changed")
    origin = json.loads(head.origin_json)
    if count == 41:
        if origin != {"kind": "v4_fit"} or parent_q5_receipt is not None:
            raise ValueError("Q41 must be the declared new TRAIN_STATIC fit")
    else:
        if (not isinstance(parent_q5_receipt, dict)
                or origin.get("kind") != "explicit_parent_q5_numeric_import"
                or origin.get("parent_train_freeze_sha256") != PARENT_TRAIN_SHA256
                or origin.get("parent_parameters_file_sha256") != parent_q5_receipt["parameters_file_sha256"]
                or origin.get("parent_schema") != parent_q5_receipt["schema"]
                or origin.get("old_execution_profile_restored") is not False
                or head.receipt()["parameter_sha256"] != parent_q5_receipt["parameter_sha256"]):
            raise ValueError("The imported Q5 arrays are not the exact actual parent TRAIN head")


def read_bound_frozen(path, expected_sha256, *, source_sha256, parent_frozen_path):
    path = Path(path).resolve()
    if _sha(path) != expected_sha256:
        raise ValueError("The pre-DEV policy binding changed")
    frozen = json.loads(path.read_text())
    parent_path = Path(parent_frozen_path).resolve()
    if _sha(parent_path) != PARENT_TRAIN_SHA256:
        raise ValueError("The actual original pre-CAL TRAIN receipt is required")
    parent = json.loads(parent_path.read_text())
    if (frozen.get("schema") != "hepta.online-portfolio.all-policies-frozen-before-DEV.v4"
            or frozen.get("source", {}).get("manifest_sha256") != source_sha256
            or frozen.get("protocol_sha256") != _sha(PROTOCOL)
            or frozen.get("parent_source_sha256") != PARENT_SOURCE_SHA256
            or frozen.get("parent_TRAIN_sha256") != PARENT_TRAIN_SHA256
            or frozen.get("parent_completion_sha256") != PARENT_COMPLETION_SHA256
            or frozen.get("parent_checkpoint_manifest_sha256") != ANCESTOR_MANIFEST_SHA256
            or set(frozen.get("models", {})) != set(dict(ANCESTORS))
            or frozen.get("parent_CAL_opened") is not False or frozen.get("fresh_DEV_constructed") is not False
            or frozen.get("fresh_DEV_requests_at_freeze") != 0 or frozen.get("optimizer_updates") != 0
            or frozen.get("failure_population_preserved") is not True
            or frozen.get("label_queries_exclude_new_Q_cost") is not True):
        raise ValueError("Formal policies were not sealed under the complete unchanged protocol")
    expected_heads = set()
    for label, _ in ANCESTORS:
        for arm in ARMS[2:]:
            expected_heads.update((f"heads/{label}/{arm}/HEAD.json", f"heads/{label}/{arm}/PARAMETERS.npz"))
        expected_heads.add(f"heads/{label}/Q41_TRAIN_ARRAYS.npz")
    if set(frozen["head_files"]) != expected_heads:
        raise ValueError("The complete Q5/Q41 parameter and training-array population changed")
    actual = {str(p.relative_to(path.parent)) for p in (path.parent / "heads").rglob("*") if p.is_file()}
    if actual != expected_heads:
        raise ValueError("The sealed heads contain missing or undeclared files")
    for relative, pin in frozen["head_files"].items():
        current = path.parent / relative
        if (current.is_symlink() or not current.resolve().is_relative_to(path.parent)
                or any(p.is_symlink() for p in current.parents if p.is_relative_to(path.parent)) or _sha(current) != pin):
            raise ValueError("A sealed head file changed or escaped its tree")
    if _sha(path.parent / "SOURCE_CV.json") != frozen["source_cv_sha256"]:
        raise ValueError("The declared TRAIN-only source-CV evidence changed")
    expected_static_seals = [item["seal_sha256"] for item in parent["complete_TRAIN_block_receipts"]
                             if item["block"]["phase"] == "TRAIN_STATIC"]
    if frozen["verified_TRAIN_STATIC_seals"] != expected_static_seals:
        raise ValueError("Q41 fitting substituted a different historical TRAIN_STATIC population")
    return frozen, parent


def load_bound_models(checkpoint_manifest, frozen_path, frozen_sha256, *, source_sha256, parent_frozen_path):
    from .model import tensor_digest
    from .sampled_execution_contract_v3 import model_execution_snapshot
    from .sampled_portfolio_runtime_v4 import make_portfolio_profile

    manifest = Path(checkpoint_manifest)
    if _sha(manifest) != ANCESTOR_MANIFEST_SHA256:
        raise ValueError("Formal online evaluation requires the original four frozen ancestor files")
    entries = {row["label"]: row for row in json.loads(manifest.read_text())["checkpoints"]}
    frozen, parent = read_bound_frozen(frozen_path, frozen_sha256, source_sha256=source_sha256,
                                      parent_frozen_path=parent_frozen_path)
    if digest(make_portfolio_profile()) != digest(frozen["runtime_profile"]):
        raise ValueError("Cold deployment changed the actual closed runtime profile or source dependencies")
    root = Path(frozen_path).resolve().parent
    models, policies, loaded = {}, {}, {}
    for ancestor, file_pin in ANCESTORS:
        entry = entries[ancestor]
        if entry["file_sha256"] != file_pin:
            raise ValueError("Ancestor label and original file identity disagree")
        model, imported = load_sampled_ancestor(manifest.parent, entry)
        record = frozen["models"][ancestor]
        if (digest(imported) != digest(record["ancestor_import"])
                or tensor_digest(model.state_dict()) != record["model_sha256"]
                or digest(model.config) != digest(record["model_config"])
                or digest(model_execution_snapshot(model)) != digest(record["execution_snapshot"])):
            raise ValueError("Cold original-model import differs from the actual TRAIN feature source")
        if set(record["heads"]) != set(ARMS[2:]) or set(record["policies"]) != set(ARMS):
            raise ValueError("A fitted head or required comparison arm was omitted")
        heads = {}
        for arm in ARMS[2:]:
            head = load_portfolio_head(root / "heads" / ancestor / arm, record["heads"][arm])
            view = {"paid_prefix_input_history_q5": "input_history", "paid_prefix_innovation_q5": "innovation"}.get(arm)
            receipt = None if view is None else parent["predictors"]["heads"][ancestor][view]
            validate_registered_head(head, arm, width=model.feature_width, parent_q5_receipt=receipt)
            heads[arm] = head
        choice = record["global_static_choice"]
        if type(choice) is not int or choice != parent["global_static"]["choices"][ancestor]:
            raise ValueError("The globally fixed comparator changed after original TRAIN selection")
        policies[ancestor] = {}
        for arm in ARMS:
            policy = OnlinePortfolioPolicyV4(arm, record["model_sha256"], PARENT_TRAIN_SHA256, heads.get(arm),
                static_schedules()[choice] if arm == "global_fixed" else None)
            if digest(policy.snapshot()) != digest(record["policies"][arm]):
                raise ValueError("A cold online policy changed its columns, arrays, source or ancestor binding")
            policies[ancestor][arm] = policy
        models[ancestor] = model
        loaded[ancestor] = {"model_sha256": record["model_sha256"], "global_static_choice": choice,
                            "policy_sha256": {arm: digest(policy.snapshot()) for arm, policy in policies[ancestor].items()}}
    return models, policies, frozen, loaded
