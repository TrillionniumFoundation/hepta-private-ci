"""One future mixed-native qualification; not run while this source is prepared."""
import hashlib
import json
from pathlib import Path

from evidence_io import Evidence
from runtime_bindings import pinned_inputs, source_guard, loaded_snapshot, preserve_loaded
from ndu_bridge.identity import digest, hash64
from ndu_bridge.native import NativeLeaves
from ndu_bridge.node import NodeOwner
from ndu_bridge.verification import qualify
from ndu_bridge.contract_cases import run_contracts


class QualificationWork:
    """One shared finite qualification account, not the Rust EpisodeCounter.

    Production calls borrow their caller's actual charge/checkpoint/reject port.
    No per-node replacement account or deadline reset is performed by NodeOwner.
    """
    def __init__(self, evidence):
        self.e, self.spent, self.first_error = evidence, 0, None

    def checkpoint(self):
        self.e.check()
        if self.first_error is not None:
            raise RuntimeError("shared qualification work account rejected")

    def charge(self, units):
        self.checkpoint()
        if type(units) is not int or units < 0 or self.spent+units > 200_000_000:
            raise ValueError("same-account structural work cap before work")
        self.spent += units

    def reject(self, error):
        if self.first_error is None:
            self.first_error = {"type": type(error).__name__, "message": str(error)}


def read_json(e, path):
    raw, row = e.read(path, maximum=2*1024*1024)
    return json.loads(raw), row


def run(root, freeze, created, bootstrap, begin):
    root = Path(root)
    e = Evidence(root, begin)
    e.read_bytes, e.write_bytes = bootstrap["read_bytes"], bootstrap["write_bytes"]
    out = {"schema": "ndu.hia.same-forward.qualification.v1", "complete": False,
           "scope": "finite hybrid host/native same-forward nodes; not full-native NDU or model training",
           "source_before": [], "source_after": [], "preflight_before": [],
           "preflight_after": [], "parent_runtime_before": [], "parent_runtime_after": [],
           "runtime_before": None, "runtime_after": None, "integration": {}, "contracts": {},
           "auxiliary_before": list(bootstrap["auxiliary"]), "auxiliary_after": [],
           "compiler_calls": 0, "old_menu_replays": 0, "model_calls": 0,
           "torch_calls": 0, "fallbacks": 0, "retries": 0}
    native, owner, work = None, None, QualificationWork(e)
    preflight, config, parent_runtime, before = None, None, None, None
    images_before = []
    try:
        out["source_before"] = source_guard(e, root, freeze, created)
        config, config_pin = read_json(e, root/"CONFIG.json")
        preflight, preflight_pin = read_json(e, root/"authority/PREFLIGHT.stdout.json")
        parent_runtime, parent_runtime_pin = read_json(e, root/"authority/PARENT_RUNTIME.json")
        binding, binding_pin = read_json(e, root/"ARTIFACT_BINDING.json")
        menu, menu_pin = read_json(e, root/"FIXED_MENU.json")
        acceptance, acceptance_pin = read_json(e, root/"ROOT_ACCEPTANCE.json")
        # This object must be Root's real future source/execution acceptance.
        # The delivered source template is null and cannot enter native preparation.
        freeze_raw, freeze_pin = e.read(root/"SOURCE_FREEZE.json", maximum=262144)
        if (type(acceptance) is not dict or acceptance.get("accepted") is not True
                or acceptance.get("accepted_by") != "/root"
                or acceptance.get("source_freeze_sha256") != hashlib.sha256(freeze_raw).hexdigest()
                or acceptance.get("menu_sha256") != menu_pin["sha256"]
                or acceptance.get("image_binding_template_sha256") != binding_pin["sha256"]):
            raise ValueError("exact Root acceptance, source freeze, menu and actual image binding required")
        hash64(acceptance.get("review_sha256"), "Root review SHA256")
        hash64(acceptance.get("session_id"), "Root session identity")
        if (config["root"] != str(root) or config["native_call_cap"] != 1024
                or config["max_work_units"] != 200_000_000
                or config["original_reference_root_calls"] != 8
                or config["original_local_vjp_calls"] != 8):
            raise ValueError("frozen finite qualification configuration changed")
        out["preflight_before"] = pinned_inputs(e, preflight, config["selectors"])
        for pin in parent_runtime:
            _, actual = e.read(pin["path"], pin)
            out["parent_runtime_before"].append(actual)
        exclude = {row["path"] for row in out["preflight_before"]}
        before = loaded_snapshot(e, root, exclude)
        out["runtime_before"] = before
        native = NativeLeaves(e, call_cap=config["native_call_cap"])
        for pin in binding["images"].values():
            _, actual = e.read(pin["path"], pin, maximum=1024*1024)
            images_before.append(actual)
        bound = dict(binding, root_admission=acceptance)
        native.prepare(bound)
        source_binding = {"retained_image_binding": native.binding,
            "source_freeze": freeze_pin, "config": config_pin, "menu": menu_pin,
            "original_image_binding": binding_pin, "root_acceptance": acceptance_pin,
            "preflight": preflight_pin, "parent_runtime": parent_runtime_pin,
            "runtime_before": before["files"]}
        out["source_binding"] = source_binding
        owner = NodeOwner(native, work, e, source_binding, acceptance["session_id"])
        qualify(owner, menu, out["integration"])
        # Exact literal/mocked ports below cannot load or enter the real images.
        run_contracts(out["contracts"], work.checkpoint)
        out["complete"] = out["integration"]["complete"] and out["contracts"]["complete"]
    except BaseException as error:
        work.reject(error)
        e.fail("mixed-native-qualification", error)
        out["complete"] = False
    finally:
        e.finalization()
        if native is not None:
            native.close()
        if preflight is not None and config is not None:
            def after_preflight():
                out["preflight_after"] = pinned_inputs(e, preflight, config["selectors"])
                if out["preflight_before"] and out["preflight_before"] != out["preflight_after"]:
                    raise ValueError("preflight actual identities changed")
            e.cleanup("post-preflight", after_preflight)
        if parent_runtime is not None:
            def after_parent_runtime():
                for pin in parent_runtime:
                    _, actual = e.read(pin["path"], pin)
                    out["parent_runtime_after"].append(actual)
                if out["parent_runtime_before"] and out["parent_runtime_before"] != out["parent_runtime_after"]:
                    raise ValueError("parent runtime identity changed")
            e.cleanup("post-parent-runtime", after_parent_runtime)
        def after_source():
            out["source_after"] = source_guard(e, root, freeze, created)
            if out["source_before"] and out["source_before"] != out["source_after"]:
                raise ValueError("new source changed during qualification")
        e.cleanup("post-source", after_source)
        def after_auxiliary():
            for pin in out["auxiliary_before"]:
                _, actual = e.read(pin["path"], pin, maximum=2*1024*1024)
                out["auxiliary_after"].append(actual)
        e.cleanup("post-bootstrap-and-root-acceptance", after_auxiliary)
        if before is not None:
            def after_loaded():
                out["runtime_after"] = loaded_snapshot(e, root,
                    {row["path"] for row in out["preflight_before"]})
                preserve_loaded(before, out["runtime_after"])
            e.cleanup("post-loaded-runtime", after_loaded)
        def after_images():
            out["images_after"] = []
            for pin in images_before:
                _, actual = e.read(pin["path"], pin, maximum=1024*1024)
                out["images_after"].append(actual)
        e.cleanup("post-image-identities", after_images)
        out["images_before"] = images_before
        out["counts"] = {"work_units": work.spent, "work_first_error": work.first_error,
                         "native": None if native is None else native.counts,
                         "node": None if owner is None else owner.counts}
        out["native_first_error"] = None if native is None else native.first_error
        out["native_late_errors"] = [] if native is None else native.late_errors
        out["owner_first_error"] = None if owner is None else owner.first_error
        out["owner_late_errors"] = [] if owner is None else owner.late_errors
        retained = (("NATIVE_ROWS.json", [] if native is None else native.rows),
                    ("NODE_ATTEMPTS.json", [] if owner is None else owner.attempts),
                    ("INTEGRATION.json", out["integration"]),
                    ("CONTRACTS.json", out["contracts"]))
        for name, value in retained:
            e.cleanup("retain:"+name, lambda name=name, value=value: e.json(name, value))
    return e.finish(out)
