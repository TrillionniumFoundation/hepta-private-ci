"""Four fixed real forwards, executed once under the unchanged process Owner."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time
import byte_inputs as bio
from byte_inputs import require
from minilm_guards import (ROOT, SOURCE, TREE, INTEGRATION, read_json, put, put_json,
                           record_error, source_snapshot, decode)
from minilm_epoch import MiniLmEpoch

OUTPUT = INTEGRATION/"numeric"


def model_snapshot(binding, deadline, rows):
    root = Path(binding["model_directory"])
    require(root.is_absolute() and root.resolve(strict=True) == root
            and all(not p.is_symlink() for p in (root, *root.parents)), "actual_model_directory")
    expected, _ = read_json(SOURCE/"MODEL_SOURCE.json", deadline)
    require(set(binding["model_files"]) == set(expected["files"]) | {"source.json"},
            "seven_exact_model_files")
    total = 0
    for name, pin in sorted(binding["model_files"].items()):
        bio.safe_relative(name)
        row = {"pin": None, "metadata": None}
        rows[name] = row
        actual, raw, metadata = bio.read_file(root/name, deadline, 32 << 20, keep=name=="source.json")
        row.update(pin=actual, metadata=metadata)
        require(actual == pin, "actual_model_full_pin:" + name)
        if name == "source.json":
            require(decode(raw) == expected, "English_original_source_metadata")
        else:
            require(actual == {k: expected["files"][name][k] for k in ("bytes", "sha256")},
                    "frozen_original_English_model:" + name)
        total += actual["bytes"]
    require(total <= 24 << 20, "complete_English_base_size")


def cpu_observation(binding):
    # Proc text is not treated as an immutable regular file. Its finite parsed
    # instruction-capability set is compared with Root's observed fixed binding.
    with open("/proc/cpuinfo", "rb") as stream:
        raw = stream.read((1 << 20)+1)
    require(len(raw) <= 1 << 20, "bounded_cpuinfo")
    groups = []
    for block in raw.decode("ascii").strip().split("\n\n"):
        item = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() in ("vendor_id", "cpu family", "model", "stepping", "flags"):
                    item[key.strip()] = value.strip()
        if item:
            require(set(item) == {"vendor_id", "cpu family", "model", "stepping", "flags"},
                    "complete_CPU_capability_row")
            item["flags"] = sorted(set(item["flags"].split()))
            require("avx2" in item["flags"], "pinned_AVX2_model_capability")
            if item not in groups:
                groups.append(item)
    require(1 <= len(groups) <= 8 and groups == binding["cpu_capabilities"],
            "actual_CPU_capability_binding")
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest(), "capabilities": groups}


def main(mode, freeze, freeze_pin, auth_sha, bootstrap):
    started = time.monotonic()
    bio.READ_CAP, bio.READ_CALL_CAP, bio.WRITE_CAP = 256 << 20, 16384, 32 << 20
    work, final = started+160, started+175
    record = {"schema": "hepta.minilm.numeric-qualification.v1", "passed": False,
        "first_error": None, "cleanup_errors": [], "source_before": {}, "source_after": {},
        "model_before": {}, "model_after": {}, "runtime": None, "checks": {},
        "outputs": {}, "bootstrap": bootstrap, "unmetered_fixed_constructor_read_cap": 24 << 20,
        "cpuinfo_requested_bytes": (1 << 20)+1, "candidate_executed_before_admission": False}
    epoch = None
    auth = binding = None
    auth_pin = binding_pin = None
    made = False
    try:
        require(mode == "numeric" and not os.path.lexists(OUTPUT)
                and INTEGRATION.resolve(strict=True) == INTEGRATION,
                "fresh_numeric_output_under_parent")
        auth, auth_row = read_json(ROOT/"AUTH_integration_v1.json", work)
        auth_pin = auth_row["pin"]
        require(auth_pin["sha256"] == auth_sha and auth["approved"] is True
                and auth["stage"] == "integration" and auth["source_freeze"] == freeze_pin,
                "approved_fixed_integration")
        OUTPUT.mkdir(mode=0o700)
        made = True
        binding, binding_row = read_json(ROOT/"NUMERIC_BINDING.source_v4.actual.json", work,
                                         auth["numeric_binding"], 4 << 20)
        binding_pin = binding_row["pin"]
        require(binding["schema"] == "hepta.minilm.inputs-and-current-epoch.v1"
                and binding["actual"] is True, "Root_observed_numeric_inputs")
        source_snapshot(freeze, freeze_pin, work, record["source_before"])
        model_snapshot(binding, work, record["model_before"])
        record["cpu"] = cpu_observation(binding)
        require(sys.pycache_prefix == str(OUTPUT/"pycache")
                and not os.path.lexists(OUTPUT/"pycache"), "fresh_no_bytecode_numeric_prefix")
        local = {str(SOURCE/name): pin for name, pin in freeze["files"].items()}
        local[str(SOURCE/"SOURCE_FREEZE.json")] = freeze_pin
        for relative, pin in freeze["numeric_source_files"].items():
            actual, _, _ = bio.read_file(TREE/relative, work, 65536)
            require(actual == pin, "actual_numeric_source_before_import")
            local[str(TREE/relative)] = pin
        epoch = MiniLmEpoch(SOURCE, OUTPUT, binding["runtime"], local, work, final)
        record["runtime"] = epoch.obs
        epoch.preflight()
        site = Path(binding["runtime"]["site"])
        require(site.is_absolute() and site.resolve(strict=True) == site
                and str(site) not in sys.path, "explicit_admitted_site_only")
        sys.path.insert(0, str(site))
        sys.path.insert(0, str(TREE/"qualification/memory-cell-v6"))
        import numpy
        import numpy.linalg
        import onnxruntime
        import tokenizers
        from v6.minilm_text_frontend import MiniLmTextFrontendV1
        from v6.minilm_text_real_checks import run_real_checks
        epoch.imports_complete(numpy, onnxruntime, tokenizers)
        for name in ("v6", "v6.encoder", "v6.minilm_text_frontend", "v6.minilm_text_real_checks"):
            tail = "__init__.py" if name == "v6" else name.split(".")[-1]+".py"
            require(Path(vars(sys.modules[name])["__file__"]).resolve(strict=True) ==
                    TREE/"qualification/memory-cell-v6/v6"/tail, "actual_frozen_module_paths")
        selection = {
            "encoder_impl_sha256": freeze["numeric_source_files"][
                "qualification/memory-cell-v6/v6/encoder.py"]["sha256"],
            "frontend_impl_sha256": freeze["numeric_source_files"][
                "qualification/memory-cell-v6/v6/minilm_text_frontend.py"]["sha256"],
            "runtime_sha256": binding_pin["sha256"]}
        record["model_load_attempted"] = True
        frontend = MiniLmTextFrontendV1(binding["model_directory"], selection)
        record["model_load_returned"] = True
        require(frontend.encoder.session.get_providers() == ["CPUExecutionProvider"],
                "actual_CPU_only_session")
        epoch.snapshot("before")
        def accept_packet(index, packet, invocation):
            require(index in (0, 1) and "PACKET_"+str(index)+".json" not in record["outputs"],
                    "one_fixed_packet_write")
            p = put(OUTPUT/("PACKET_"+str(index)+".json"), packet, work, 131072)
            record["outputs"]["PACKET_"+str(index)+".json"] = p
            i = put(OUTPUT/("INVOCATION_"+str(index)+".json"), invocation, work, 65536)
            record["outputs"]["INVOCATION_"+str(index)+".json"] = i
            return {"packet_bytes": p["pin"]["bytes"], "packet_sha256": p["pin"]["sha256"],
                    "invocation_bytes": i["pin"]["bytes"], "invocation_sha256": i["pin"]["sha256"]}
        run_real_checks(frontend, auth["scopes"], record["checks"], accept_packet)
        require(record["checks"]["actual_forward_attempts"] == 4
                and record["checks"]["actual_forward_returns"] == 4, "exact_four_real_forwards")
    except BaseException as exc:
        record_error(record, exc)
    finally:
        if epoch is not None and "before" in epoch.obs["snapshots"]:
            try:
                epoch.snapshot("after")
            except BaseException as exc:
                record_error(record, exc)
        if binding is not None:
            try:
                model_snapshot(binding, final, record["model_after"])
                require(record["model_before"] == record["model_after"], "same_model_before_after")
                actual, _, _ = bio.read_file(ROOT/"NUMERIC_BINDING.source_v4.actual.json", final, 4 << 20)
                require(actual == binding_pin, "same_numeric_input_binding_after")
            except BaseException as exc:
                record_error(record, exc)
        try:
            source_snapshot(freeze, freeze_pin, final, record["source_after"])
            require(record["source_before"] == record["source_after"], "same_source_before_after")
            if auth_pin is not None:
                actual, _, _ = bio.read_file(ROOT/"AUTH_integration_v1.json", final, 65536)
                require(actual == auth_pin, "same_AUTH_after")
        except BaseException as exc:
            record_error(record, exc)
        record["io"] = dict(bio.IO)
        record["cleanup_errors"].extend(bio.CLEANUP)
        record["elapsed_seconds"] = time.monotonic()-started
        record["passed"] = (record["first_error"] is None and not record["cleanup_errors"]
            and record["checks"].get("passed") is True
            and epoch is not None and epoch.obs["snapshots"].get("after", {}).get("complete") is True)
        if made:
            try:
                checks = put_json(OUTPUT/"REAL_CHECKS.json", record["checks"], final, 512 << 10)
                record["outputs"]["REAL_CHECKS.json"] = checks
                result = put_json(OUTPUT/"RESULT.json", record, final, 16 << 20)
                members = {k: v["pin"] for k, v in record["outputs"].items()}
                members["RESULT.json"] = result["pin"]
                put_json(OUTPUT/"MANIFEST.json", members, final, 65536)
            except BaseException as exc:
                record_error(record, exc)
                record["passed"] = False
        print(json.dumps({"passed": record["passed"], "first_error": record["first_error"],
                          "output": str(OUTPUT)}, sort_keys=True), flush=True)
    return 0 if record["passed"] else 1
