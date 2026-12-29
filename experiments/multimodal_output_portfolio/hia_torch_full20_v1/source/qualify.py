"""Four saved full20 objectives in real Torch; no old menus or optimization."""
import hashlib
import json
from pathlib import Path

from evidence_io import Evidence
from runtime_bindings import pinned_inputs, source_guard, loaded_snapshot
from torch_runtime import (validate_parent, critical_files, import_bound, versions,
                           route_snapshot, preserve_routes)
from ndu_bridge.identity import hash64
from ndu_bridge.native import NativeLeaves
from ndu_torch_bridge.work import QualificationBudget
from ndu_torch_full20.inputs import load as load_saved_inputs, after as saved_inputs_after


def read_json(e, path):
    raw, pin = e.read(path, maximum=2*1024*1024)
    return json.loads(raw), pin


def run(root, freeze, created, bootstrap, begin):
    root, native = Path(root), None
    e = Evidence(root, begin)
    e.read_bytes, e.write_bytes = bootstrap["read_bytes"], bootstrap["write_bytes"]
    budget = QualificationBudget(e)
    out = {"schema": "ndu.hia.torch-full20.qualification.v1", "complete": False,
           "scope": "four saved fixed two-date controls, real first-order CPU Torch and mixed HIA leaves",
           "source_before": [], "source_after": [], "preflight_before": [], "preflight_after": [],
           "parent_runtime_before": [], "parent_runtime_after": [],
           "standard_runtime_before": None, "standard_runtime_after": [],
           "torch_critical_before": [], "torch_critical_after": [],
           "torch_routes_before": None, "torch_routes_after": None,
           "auxiliary_before": list(bootstrap["auxiliary"]), "auxiliary_after": [],
           "images_before": [], "images_after": [], "integration": {}, "scientific_inputs": {},
           "compiler_calls": 0, "old_menu_replays": 0, "encoder_or_generative_model_calls": 0,
           "optimizer_steps": 0, "fallbacks": 0, "retries": 0,
           "complete_torch_transitive_byte_closure": False}
    preflight, config, parent_runtime, profile, site, routes = (None,)*6
    try:
        out["source_before"] = source_guard(e, root, freeze, created)
        config, config_pin = read_json(e, root/"CONFIG.json")
        preflight, preflight_pin = read_json(e, root/"authority/PREFLIGHT.stdout.json")
        parent_runtime, runtime_pin = read_json(e, root/"authority/PARENT_RUNTIME.json")
        parent, parent_pin = read_json(e, root/"authority/PARENT_BRIDGE_ACCEPTED_RESULT.extract.json")
        torch_parent, torch_parent_pin = read_json(e, root/"authority/TORCH_ENVIRONMENT.original-extract.json")
        binding, binding_pin = read_json(e, root/"ARTIFACT_BINDING.json")
        menu, menu_pin = read_json(e, root/"FIXED_MENU.json")
        input_port, input_port_pin = read_json(e, root/"ORIGINAL_INPUTS.json")
        torch_actual, torch_actual_pin = read_json(e, root/"authority/PARENT_TORCH_RESULT_EXPECTATION.json")
        acceptance, acceptance_pin = read_json(e, root/"ROOT_ACCEPTANCE.json")
        freeze_raw, freeze_pin = e.read(root/"SOURCE_FREEZE.json", maximum=262144)
        if (type(acceptance) is not dict or acceptance.get("schema") != "ndu.hia.torch-full20.root-admission.v1"
                or acceptance.get("accepted") is not True
                or acceptance.get("accepted_by") != "/root"
                or acceptance.get("source_freeze_sha256") != hashlib.sha256(freeze_raw).hexdigest()
                or acceptance.get("menu_sha256") != menu_pin["sha256"]
                or acceptance.get("image_binding_template_sha256") != binding_pin["sha256"]
                or acceptance.get("torch_environment_extract_sha256") != torch_parent_pin["sha256"]
                or acceptance.get("original_inputs_sha256") != input_port_pin["sha256"]
                or acceptance.get("parent_torch_expectation_sha256") != torch_actual_pin["sha256"]
                or acceptance.get("accepted_parent_torch_result") != torch_actual["expected_result"]
                or acceptance.get("accepted_parent_P160_result") != input_port["parent_p160_identity"]):
            raise ValueError("actual Root acceptance of exact source/menu/images/Torch scope required")
        hash64(acceptance.get("review_sha256"), "Root review")
        hash64(acceptance.get("session_id"), "Root session")
        hash64(acceptance.get("parent_torch_actual_review_sha256"), "Root actual Torch review")
        if (config["root"] != str(root) or config["native_call_cap"] != 1024
                or config["max_work_units"] != 200_000_000 or config["guard_work_cap"] != 1_000_000
                or config["original_reference_root_calls"] != 0
                or config["original_local_vjp_calls"] != 0 or config["contract_only_cases"] != 0
                or config["limits"] != menu["limits"]):
            raise ValueError("fixed Torch qualification scope and limits changed")
        if (parent["complete"] is not True or parent["first_error"] is not None
                or parent["late_errors"] or parent["native_first_error"] is not None
                or parent["counts"]["native"]["native_returns"] != 149
                or parent["counts"]["node"]["forward_completed"] != 8
                or parent["counts"]["node"]["backward_completed"] != 8):
            raise ValueError("actual successful no-Torch bridge predecessor required")
        parent_images = {row["path"]: row for row in parent["images_before"]}
        if any(pin != parent_images.get(pin["path"]) for pin in binding["images"].values()):
            raise ValueError("same five actual ELF paths/pins required")
        out["preflight_before"] = pinned_inputs(e, preflight, config["selectors"])
        for pin in parent_runtime:
            _, actual = e.read(pin["path"], pin)
            out["parent_runtime_before"].append(actual)
        out["standard_runtime_before"] = loaded_snapshot(e, root,
            {row["path"] for row in out["preflight_before"]})
        profile, site = validate_parent(torch_parent)
        out["torch_critical_before"] = critical_files(e, profile)
        out["torch_import"] = import_bound(profile, site)
        out["torch_packages_before"] = versions(profile, site)
        from ndu_torch_full20.qualification import qualify
        routes = route_snapshot(e)
        out["torch_routes_before"] = routes
        native = NativeLeaves(e, call_cap=1024)
        for pin in binding["images"].values():
            _, actual = e.read(pin["path"], pin, maximum=1024*1024)
            out["images_before"].append(actual)
        native.prepare(dict(binding, root_admission=acceptance))
        source_binding = {"retained_image_binding": native.binding,
            "source_freeze": freeze_pin, "config": config_pin, "menu": menu_pin,
            "original_image_binding": binding_pin, "root_acceptance": acceptance_pin,
            "preflight": preflight_pin, "parent_runtime": runtime_pin,
            "actual_parent": parent_pin, "torch_parent": torch_parent_pin,
            "original_inputs_port": input_port_pin, "actual_torch_expectation": torch_actual_pin,
            "actual_torch_result_accepted_by_Root": acceptance["accepted_parent_torch_result"],
            "actual_p160_result_accepted_by_Root": acceptance["accepted_parent_P160_result"],
            "torch_critical_files": out["torch_critical_before"],
            "torch_packages": out["torch_packages_before"],
            "runtime_scope": "named byte pins plus observed routes; not complete Torch closure"}
        out["source_binding"] = source_binding
        cases = load_saved_inputs(e, root, input_port, budget, out["scientific_inputs"])
        with native.reference_environment():
            qualify(native, e, source_binding, acceptance["session_id"], menu, budget,
                    out["integration"], cases)
        out["complete"] = out["integration"]["complete"]
    except BaseException as error:
        budget.reject(error)
        e.fail("full20-torch-native-qualification", error)
        out["complete"] = False
    finally:
        e.finalization()
        if native is not None:
            e.cleanup("close-native-images", native.close)
        if out["scientific_inputs"]:
            e.cleanup("post-scientific-inputs", lambda: saved_inputs_after(e, out["scientific_inputs"]))
        if preflight is not None and config is not None:
            def after_preflight():
                out["preflight_after"] = pinned_inputs(e, preflight, config["selectors"])
                if out["preflight_before"] and out["preflight_before"] != out["preflight_after"]:
                    raise ValueError("preflight byte identity changed")
            e.cleanup("post-preflight", after_preflight)
        if parent_runtime is not None:
            def after_parent_runtime():
                for pin in parent_runtime:
                    _, actual = e.read(pin["path"], pin)
                    out["parent_runtime_after"].append(actual)
                if out["parent_runtime_before"] and out["parent_runtime_before"] != out["parent_runtime_after"]:
                    raise ValueError("parent runtime identity changed")
            e.cleanup("post-parent-runtime", after_parent_runtime)
        if out["standard_runtime_before"] is not None:
            def after_standard():
                for pin in out["standard_runtime_before"]["files"]:
                    _, actual = e.read(pin["path"], pin)
                    out["standard_runtime_after"].append(actual)
            e.cleanup("post-named-standard-runtime", after_standard)
        if profile is not None and out["torch_critical_before"]:
            def after_torch():
                out["torch_critical_after"] = critical_files(e, profile, out["torch_critical_before"])
                out["torch_packages_after"] = versions(profile, site)
                if out["torch_critical_after"] != out["torch_critical_before"]:
                    raise ValueError("four pinned Torch/NumPy module files changed")
            e.cleanup("post-torch-critical-files-and-versions", after_torch)
        if routes is not None:
            def after_routes():
                out["torch_routes_after"] = route_snapshot(e)
                preserve_routes(routes, out["torch_routes_after"])
            e.cleanup("post-runtime-routes-and-metadata", after_routes)
        def after_source():
            out["source_after"] = source_guard(e, root, freeze, created)
            if out["source_before"] and out["source_before"] != out["source_after"]:
                raise ValueError("frozen adapter/parent source changed")
        e.cleanup("post-source", after_source)
        def after_auxiliary():
            for pin in out["auxiliary_before"]:
                _, actual = e.read(pin["path"], pin, maximum=2*1024*1024)
                out["auxiliary_after"].append(actual)
        e.cleanup("post-bootstrap-root-acceptance", after_auxiliary)
        def after_images():
            for pin in out["images_before"]:
                _, actual = e.read(pin["path"], pin, maximum=1024*1024)
                out["images_after"].append(actual)
        e.cleanup("post-image-identities", after_images)
        out["counts"] = {"work": budget.report(),
                         "native": None if native is None else native.counts,
                         "adapter": out["integration"].get("adapter_counts"),
                         "node": out["integration"].get("node_counts")}
        out["native_first_error"] = None if native is None else native.first_error
        out["native_late_errors"] = [] if native is None else native.late_errors
        for name, value in (("NATIVE_ROWS.json", [] if native is None else native.rows),
                            ("TORCH_INTEGRATION.json", out["integration"]),
                            ("RUNTIME_ROUTES_BEFORE.json", out["torch_routes_before"]),
                            ("RUNTIME_ROUTES_AFTER.json", out["torch_routes_after"])):
            e.cleanup("retain:"+name, lambda name=name, value=value: e.json(name, value))
    return e.finish(out)
