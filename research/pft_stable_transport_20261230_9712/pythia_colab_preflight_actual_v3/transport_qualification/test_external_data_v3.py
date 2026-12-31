"""Bounded synthetic boundary controls; no ML import, preparation or cloud call."""
import base64
import copy
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import sys
import tempfile
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent
PREPARED = ROOT / "prepared_v3"
NORMAL_SHA = "1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9"
FREEZE_SHA = "b2b5092c0b96bf35cd6f8300ca7baba4d7003dfd6bdf7a4ab249666aaba55cb8"
PROTOCOL_SHA = "28b14f7feeeff1209f66e96dcfbd0e5d621b1d7cdc390e618e558f602c0b4b32"
SOURCES = ("test_external_data_v3.py", "external_data_v3.py", "bounded_bundle_v3.py.in",
           "contract_sources/colab_private_cpu600.py", "prepared_v3/SOURCE_FREEZE.json",
           "prepared_v3/PROTOCOL_V1.json", "prepared_v3/GREEDY_COLAB_PREFLIGHT_V3.py",
           "prepared_v3/PRIVATE_INPUT_MANIFEST_V3.private.json")
REPORT = {"schema": "hepta.greedy-colab-preflight.external-data-controls.v3",
    "groups_attempted": 0, "groups_completed": 0, "checks_attempted": 0, "checks_completed": 0,
    "cases": [], "new_tokenizer_calls": 0, "new_model_instances": 0, "new_forwards": 0,
    "cloud_calls": 0, "old_suites_repeated": 0, "actual_metadata_payloads_decoded": 0,
    "scope": "synthetic loader and local read-only declaration checks; not cloud execution qualification"}


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encode(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False) + "\n").encode()


def source_snapshot():
    return {name: identity((ROOT / name).read_bytes()) for name in SOURCES}


def check(value, label):
    REPORT["checks_attempted"] += 1
    if not value:
        raise AssertionError(label)
    REPORT["checks_completed"] += 1


def reject(function, fragment):
    REPORT["checks_attempted"] += 1
    try:
        function()
    except ValueError as error:
        if fragment not in str(error):
            raise AssertionError((fragment, str(error)))
    else:
        raise AssertionError("expected rejection: " + fragment)
    REPORT["checks_completed"] += 1


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="synthetic-json-") as directory:
        parent = Path(directory).resolve()
        inputs = parent / "inputs"
        inputs.mkdir()
        data = {"config.json": b'{"test":1}\n', "tokenizer.json": b'{"test":2}\n',
                "tokenizer_config.json": b'{"test":3}\n'}
        for name, raw in data.items():
            (inputs / name).write_bytes(raw)
        inventory = [{"name": name, **identity(raw)} for name, raw in sorted(data.items())]
        external = {"metadata/" + name: {"name": name, **identity(raw)} for name, raw in data.items()}
        manifest = {"files": {"metadata/" + name: identity(raw) for name, raw in data.items()},
                    "external_inputs": external}
        contract = {"schema": "hepta-colab-private-inputs-cpu600-v1",
            "resource_profile": "private-ml-cpu600-as16g-art96m-v1", "data_classification": "public_metadata",
            "transport_classification": "private_authenticated_transport", "files": inventory,
            "total_bytes": sum(map(len, data.values())), "manifest_sha256": "1" * 64}
        protocol = {"request_id": "synthetic-json-controls", "external_input_contract": contract}
        attestation = {"schema": "hepta-colab-private-input-attestation-cpu600-v1",
            "manifest_sha256": "1" * 64, "files": inventory, "total_bytes": contract["total_bytes"],
            "router_binding": {"task_id": protocol["request_id"], "intent_sha256": "2" * 64,
                               "account_identity_sha256": "3" * 64},
            "all_file_bytes_verified_before_child": True, "all_file_bytes_unchanged_after_child": None,
            "input_root": str(inputs)}
        path = parent / "hepta-input-attestation.json"
        path.write_bytes(encode(attestation))
        keys = {"HEPTA_PRIVATE_INPUT_ROOT": str(inputs), "HEPTA_PRIVATE_INPUT_ATTESTATION": str(path)}
        original = {key: os.environ.get(key) for key in keys}
        os.environ.update(keys)
        try:
            yield inputs, path, data, manifest, protocol, attestation
        finally:
            for key, value in original.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value


def initialize():
    freeze_raw = (PREPARED / "SOURCE_FREEZE.json").read_bytes()
    protocol_raw = (PREPARED / "PROTOCOL_V1.json").read_bytes()
    check(identity(freeze_raw)["sha256"] == FREEZE_SHA, "freeze identity")
    check(identity(protocol_raw)["sha256"] == PROTOCOL_SHA, "protocol identity")
    freeze, protocol = json.loads(freeze_raw), json.loads(protocol_raw)
    helper_raw = (ROOT / "external_data_v3.py").read_bytes()
    template_raw = (ROOT / "bounded_bundle_v3.py.in").read_bytes()
    check(identity(helper_raw) == freeze["files"]["external_data_v3.py"], "frozen helper")
    check(identity(template_raw) == freeze["files"]["bounded_bundle.py.in"], "frozen template")
    helper, template = {"__name__": "test_external_helper"}, {"__name__": "test_template"}
    exec(compile(helper_raw, "external_data_v3.py", "exec"), helper)
    exec(compile(template_raw, "bounded_bundle_v3.py.in", "exec"), template)
    return helper, template, freeze, protocol


def group_normal_declaration():
    raw = (ROOT / "contract_sources/colab_private_cpu600.py").read_bytes()
    check(identity(raw)["sha256"] == NORMAL_SHA, "normal source identity")
    namespace = {"__name__": "readonly_cpu600_contract"}
    exec(compile(raw, "colab_private_cpu600.py", "exec"), namespace)
    declaration, inventory = namespace["declaration"](
        (PREPARED / "PRIVATE_INPUT_MANIFEST_V3.private.json").read_bytes(), P["request_id"])
    check(inventory == P["external_input_contract"]["files"], "normal declaration inventory")
    check(declaration["total_bytes"] == 2119574, "normal declaration total")
    check(P["resource_profile"]["cpu_soft_seconds"] == 90 and
          P["resource_profile"]["cpu_hard_seconds"] == 91 and
          P["resource_profile"]["wall_seconds"] == 120, "inner budget retained")


def group_roundtrip():
    with fixture() as (_, _, data, manifest, protocol, _):
        receipt = {}
        for stage in ("before", "after"):
            got = H["load_external_inputs"](manifest, protocol, receipt, T["read_bound"], stage)
            check(got == {"metadata/" + name: raw for name, raw in data.items()}, "exact synthetic bytes")
            check(receipt["file_io"][stage]["completed"] == 4, "attestation plus three data reads")
        check(receipt["before"] == receipt["after"], "pre/post identical binding")
        REPORT["synthetic_roundtrip_io"] = receipt["file_io"]


def group_changed_data():
    with fixture() as (inputs, _, _, manifest, protocol, _):
        receipt = {}
        H["load_external_inputs"](manifest, protocol, receipt, T["read_bound"], "before")
        (inputs / "tokenizer.json").write_bytes(b'{"test":9}\n')
        reject(lambda: H["load_external_inputs"](manifest, protocol, receipt, T["read_bound"], "after"),
               "external_full_file_identity")
        check(receipt["file_io"]["after"]["attempted"] == 3 and "after" not in receipt, "partial changed-byte trace")
        REPORT["synthetic_failed_io"] = receipt["file_io"]["after"]


def group_attestation_binding():
    mutations = [("schema", "other", "external_attestation_schema"),
        ("manifest_sha256", "4" * 64, "external_attestation_inventory"),
        ("files", [], "external_attestation_inventory"),
        ("total_bytes", 1, "external_attestation_inventory"),
        ("input_root", "/invalid-root", "external_attestation_inventory"),
        ("all_file_bytes_verified_before_child", False, "external_attestation_before_outer_exit"),
        ("all_file_bytes_unchanged_after_child", True, "external_attestation_before_outer_exit")]
    with fixture() as (_, path, _, manifest, protocol, original):
        for key, value, reason in mutations:
            changed = copy.deepcopy(original)
            changed[key] = value
            path.write_bytes(encode(changed))
            reject(lambda: H["load_external_inputs"](manifest, protocol, {}, T["read_bound"], "bad"), reason)
        for key, value, reason in (("task_id", "wrong-task", "external_task_binding"),
                                  ("intent_sha256", "xyz", "external_router_digest_format")):
            changed = copy.deepcopy(original)
            changed["router_binding"][key] = value
            path.write_bytes(encode(changed))
            reject(lambda: H["load_external_inputs"](manifest, protocol, {}, T["read_bound"], "bad"), reason)


def group_namespace():
    with fixture() as (inputs, path, _, manifest, protocol, _):
        (inputs / "extra.py").write_bytes(b"pass\n")
        reject(lambda: H["load_external_inputs"](manifest, protocol, {}, T["read_bound"], "bad"), "external_input_namespace")
        (inputs / "extra.py").unlink()
        (path.parent / "target.json").write_bytes((inputs / "tokenizer.json").read_bytes())
        (inputs / "tokenizer.json").unlink()
        (inputs / "tokenizer.json").symlink_to(path.parent / "target.json")
        reject(lambda: H["load_external_inputs"](manifest, protocol, {}, T["read_bound"], "bad"), "external_path_identity")


def group_descriptors():
    with fixture() as (_, _, _, original, protocol, _):
        for key, value, reason in (("name", "other.json", "external_descriptor_name_or_size"),
                ("bytes", True, "external_descriptor_name_or_size"),
                ("bytes", (3 << 20) + 1, "external_descriptor_name_or_size"),
                ("sha256", "no", "external_descriptor_hash")):
            manifest = copy.deepcopy(original)
            manifest["external_inputs"]["metadata/tokenizer.json"][key] = value
            reject(lambda: H["declarations"](manifest, protocol), reason)
        manifest = copy.deepcopy(original)
        manifest["external_inputs"]["source/extra.py"] = {"name": "extra.py"}
        reject(lambda: H["declarations"](manifest, protocol), "external_exact_json_roster")
        manifest = copy.deepcopy(original)
        manifest["files"]["metadata/config.json"]["sha256"] = "5" * 64
        reject(lambda: H["declarations"](manifest, protocol), "external_freeze_identity")


def group_malformed_and_bounded():
    with fixture() as (_, path, _, manifest, protocol, _):
        for raw, reason in ((b'{"x":1,"x":2}', "external_duplicate_json_key"),
                (b'{"x":NaN}', "external_nonfinite_json"),
                (b" " * 65537, "file cap")):
            path.write_bytes(raw)
            receipt = {}
            reject(lambda: H["load_external_inputs"](manifest, protocol, receipt, T["read_bound"], "bad"), reason)
            check(receipt["file_io"]["bad"]["attempted"] == 1, "bounded attestation read attempt")
        os.environ["HEPTA_PRIVATE_INPUT_ROOT"] = "relative"
        reject(lambda: H["load_external_inputs"](manifest, protocol, {}, T["read_bound"], "bad"), "external_path_identity")


def group_archive_split():
    namespace = {"__name__": "synthetic_archive_admission"}
    bundle = (PREPARED / "GREEDY_COLAB_PREFLIGHT_V3.py").read_bytes()
    check(len(bundle) == 103745 and len(bundle) <= 262144, "source cap")
    exec(compile(bundle, "GREEDY_COLAB_PREFLIGHT_V3.py", "exec"), namespace)
    original, manifest, protocol = namespace["admit"]({})
    check(set(original) == (set(manifest["files"]) - set(manifest["external_inputs"])) | {"SOURCE_FREEZE.json"}, "source data split")
    check(protocol == P and len(original) == 28, "frozen production archive")
    for mode in ("missing_code", "data_in_code", "changed_code"):
        members = dict(original)
        if mode == "missing_code":
            members.pop("source/greedy_core.py")
        elif mode == "data_in_code":
            members["metadata/tokenizer.json"] = b"{}"
        else:
            members["source/greedy_core.py"] += b"\n"
        memory = io.BytesIO()
        with zipfile.ZipFile(memory, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, raw in members.items():
                archive.writestr(name, raw)
        raw = memory.getvalue()
        namespace["ARCHIVE_B64"] = base64.b64encode(raw).decode()
        namespace["ARCHIVE_SHA256"] = identity(raw)["sha256"]
        reject(lambda: namespace["admit"]({}), "frozen code member identity" if mode == "changed_code" else "frozen code member roster")


def main(output):
    global H, T, F, P
    started = time.monotonic()
    REPORT["status"] = "failed"
    try:
        REPORT["source_before"] = source_snapshot()
        H, T, F, P = initialize()
        groups = (group_normal_declaration, group_roundtrip, group_changed_data, group_attestation_binding,
                  group_namespace, group_descriptors, group_malformed_and_bounded, group_archive_split)
        for function in groups:
            REPORT["groups_attempted"] += 1
            row = {"name": function.__name__, "status": "failed"}
            print(json.dumps({"group": function.__name__, "event": "attempted"}), flush=True)
            start = time.monotonic()
            try:
                function()
                row["status"] = "passed"
                REPORT["groups_completed"] += 1
            except BaseException as error:
                row.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
            row["wall_seconds"] = time.monotonic() - start
            REPORT["cases"].append(row)
            print(json.dumps({"group": function.__name__, "event": row["status"]}), flush=True)
        REPORT["source_after"] = source_snapshot()
        check(REPORT["source_before"] == REPORT["source_after"], "source identities unchanged")
        if REPORT["groups_completed"] == 8 and REPORT["checks_attempted"] == REPORT["checks_completed"]:
            REPORT["status"] = "passed"
    except BaseException as error:
        REPORT.update(error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    finally:
        REPORT["body_wall_seconds_before_output"] = time.monotonic() - started
        usage = resource.getrusage(resource.RUSAGE_SELF)
        REPORT["self_observed_usage_before_output"] = {"cpu_user_seconds": usage.ru_utime,
            "cpu_system_seconds": usage.ru_stime, "peak_rss_kib": usage.ru_maxrss}
        REPORT["cost_scope"] = "inner observations through final report assembly; outer owned-child operator records terminal cost"
        try:
            raw = encode(REPORT)
            if len(raw) > 1 << 20:
                raise ValueError("control report cap")
            with Path(output).open("xb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException as error:
            REPORT.update(status="failed", receipt_write_error={"type": type(error).__name__, "error": str(error)})
            print(json.dumps(REPORT, sort_keys=True, allow_nan=False), flush=True)
    return 0 if REPORT["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
