"""Historical Colab V1 builder retained for provenance; main is disabled in ROG V2."""
import argparse
import ast
import base64
import hashlib
import json
from pathlib import Path
import sys
import stat
import time
import zlib

HERE = Path(__file__).resolve(strict=True).parent
sys.path.insert(0, str(HERE))
from actions_io import Failure, bounded_read, pin, put, write_bytes
from transport_binding import absolute, require
from transport_limits import ACTIVE, ARCHIVE_NAMES, CAPS, DELIVERY_NAME, FREEZE_SHA, PYTHON, REQUEST
from transport_limits import declared_science


def body(path, expected=None):
    path = absolute(path)
    raw = bounded_read(path, 2097152)
    if expected is not None:
        require(pin(raw) == {k: expected[k] for k in ("bytes", "sha256")}, "BUILD_INPUT_EXACT")
    return raw


def dump(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2) + "\n").encode("ascii")


def parameter_names(raw):
    tree = ast.parse(raw)
    flags = {n.args[0].value for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "add_argument" and n.args and isinstance(n.args[0], ast.Constant)}
    require(flags == {"--source-root", "--source-freeze", "--source-freeze-sha256", "--output"},
            "ORIGINAL_ENTRY_FLAGS")
    return flags


def build(args, state):
    started = time.monotonic()
    config_path = absolute(args.config)
    config_raw = body(config_path)
    require(pin(config_raw)["sha256"] == args.config_sha256, "CONFIG_PIN")
    cfg = json.loads(config_raw)
    require(cfg["schema"] == "hepta.f64-residual32.metadata-build-config.v1"
            and cfg["status"] == "CONCRETE_METADATA_BUILD_CONFIG", "CONFIG_SCHEMA")
    freeze_path = HERE / "TRANSPORT_SOURCE_FREEZE_V1.json"
    freeze_raw = body(freeze_path)
    require(pin(freeze_raw)["sha256"] == args.transport_freeze_sha256, "TRANSPORT_FREEZE_PIN")
    freeze = json.loads(freeze_raw)
    require(freeze["schema"] == "hepta.f64-residual32.transport-source-freeze.v1"
            and len(freeze["files"]) <= 28, "TRANSPORT_FREEZE_SCHEMA")
    before = {str(config_path): pin(config_raw), str(freeze_path): pin(freeze_raw)}
    transport, ast_files = {}, []
    for row in freeze["files"]:
        name = row["path"]
        require(type(name) is str and "/" not in name and name.isascii()
                and name not in transport, "TRANSPORT_FILE_NAME")
        path = HERE / name
        raw = body(path, row)
        transport[name] = raw
        before[str(path)] = pin(raw)
        if name.endswith(".py"):
            ast.parse(raw, filename=str(path))
            ast_files.append(str(path))
    require(ACTIVE <= set(transport) and "PUBLIC_ENTRY.py.in" in transport, "COMPLETE_TRANSPORT")
    source, originals, entry_count = absolute(cfg["source_root"]), {}, 0
    for path in sorted(source.rglob("*")):
        entry_count += 1
        require(entry_count <= 512 and (stat.S_ISREG(path.lstat().st_mode)
                or stat.S_ISDIR(path.lstat().st_mode)), "BOUNDED_UNLINKED_SOURCE")
        if path.is_file():
            name, raw = path.relative_to(source).as_posix(), body(path)
            originals[name] = raw
            before[str(path)] = pin(raw)
            if name.endswith(".py"):
                ast.parse(raw, filename=str(path))
                ast_files.append(str(path))
    require(len(originals) == 57 and pin(originals["SOURCE_FREEZE_V1.json"])["sha256"] == FREEZE_SHA,
            "FIFTY_SEVEN_UNCHANGED_ORIGINALS")
    science = json.loads(originals["SOURCE_FREEZE_V1.json"])
    require(science["schema"] == "hepta.f64-residual-qualification.source-freeze.v1"
            and len(science["payload"]) == 54, "ORIGINAL_SCIENCE_FREEZE")
    wanted = {r["relative_path"] for r in science["payload"]}
    wanted |= {"SOURCE_FREEZE_V1.json", "SOURCE_CANDIDATE_V1.json", "SOURCE_LOCATIONS_V1.json"}
    require(wanted == set(originals), "EXACT_SCIENCE_CLOSURE")
    for row in science["payload"]:
        raw = originals[row["relative_path"]]
        require(pin(raw) == {k: row[k] for k in ("bytes", "sha256")}
                and len(raw.splitlines()) == row["lines"], "ORIGINAL_PAYLOAD_PIN")
    caps, normal = declared_science()
    budget = json.loads(originals["ARTIFACT_CONTRACT_V1.json"])
    require(len(normal) == 153 and len(caps) == 274
            and {r["path"]: r["maximum_bytes"] for r in budget["files"]} == caps
            and sorted(r["path"] for r in budget["files"] if r["normal"]) == normal
            and budget["science_inclusive_bytes_limit"] == CAPS["science_bytes"]
            and budget["normal_per_record_caps_bytes"] == 37324032
            and budget["first_unexpected_outcome_conservative_all_retention_bytes"] == 44664192,
            "INDEPENDENT_ARTIFACT_NAMES_AND_CAPS")
    requirements = json.loads(originals["RUN_REQUIREMENTS_V1.json"])
    require(requirements["fixed_calls"]["candidate"] == 32
            and requirements["fixed_calls"]["expected_refusals"] == 22
            and requirements["fixed_calls"]["positive_returns_expected"] == 10
            and requirements["fixed_work_bounds"]["candidate_attempts_including_first_over"] == 131104
            and requirements["science"]["phase_seconds"] == 180
            and requirements["tree"]["maximum_seconds"] == 240
            and requirements["outer"]["maximum_seconds"] == 300, "ORIGINAL_FIXED_WORK")
    flags = parameter_names(originals["science_repo/f64_residual_qualification_v1/q_entry.py"])
    expected_prerequisites = json.loads(transport["PREREQUISITE_PINS_V1.json"])["files"]
    require(set(cfg["prerequisites"]) == set(expected_prerequisites), "FIVE_BOUND_PREREQUISITES")
    prerequisites = {}
    for name, expected in expected_prerequisites.items():
        require("/" not in name and name.endswith(".json"), "PREREQUISITE_NAME")
        row = cfg["prerequisites"][name]
        require({k: row[k] for k in ("bytes", "sha256")} ==
                {k: expected[k] for k in ("bytes", "sha256")}, "PREREQUISITE_PIN_BINDING")
        path = absolute(row["path"])
        raw = body(path, expected)
        prerequisites[name] = raw
        before[str(path)] = pin(raw)
    prerequisites["TRANSPORT_SOURCE_FREEZE_V1.json"] = freeze_raw
    gate = json.loads(prerequisites["ROOT_COMBINED_SOURCE_GATE_V1.json"])
    require(gate["schema"] == "hepta.f64-residual-qualification.root-combined-source-gate.v1"
            and gate["status"] == "SOURCE_ACCEPTED_CONCRETE_TRANSPORT_PENDING"
            and gate["freeze"] == pin(originals["SOURCE_FREEZE_V1.json"])
            and gate["confirmed_source_blockers"] == []
            and gate["authorization"]["concrete_transport_source_and_metadata_build"] is True
            and gate["authorization"]["scientific_execution_now"] is False, "SOURCE_ONLY_SCIENCE_GATE")
    env = json.loads(prerequisites["TRAINABLE42_ENVIRONMENT.json"])
    require(env["python312_candidates"] == [PYTHON] and env["candidate_calls"] == 0,
            "HISTORICAL_PYTHON_IDENTITY_NOT_CURRENT_READINESS")
    run = {"schema": "hepta.f64-residual32.portable-run.v1", "request_id": REQUEST,
           "execution_route": "hepta_colab_public", "python_binary": PYTHON, "selected_cpu": 0,
           "caps": CAPS, "maximum_scientific_executions": 1, "automatic_retries": 0,
           "external_data_inputs": [], "science_freeze": pin(originals["SOURCE_FREEZE_V1.json"]),
           "source_originals": {n: pin(r) for n, r in sorted(originals.items())},
           "transport_files": {n: pin(transport[n]) for n in sorted(ACTIVE)},
           "transport_support_files": {n: pin(r) for n, r in sorted(transport.items()) if n not in ACTIVE},
           "prerequisites": {n: pin(r) for n, r in sorted(prerequisites.items())},
           "static_extra_reserves": {"packet_bytes": 1048576, "public_source_bytes": 262144},
           "normal_science_paths": normal, "failure_science_paths": sorted(set(caps) - set(normal)),
           "science_file_caps": caps, "candidate_calls": 32, "positive_returns": 10, "expected_refusals": 22,
           "extra_reader_kernel_calls": 0, "native_calls": 0, "neural_calls": 0,
           "science_argv_template": ["{PYTHON}", "-B", "-I", "{SOURCE}/qualify_f64.py",
                "--source-root", "{SOURCE}", "--source-freeze", "{SOURCE}/SOURCE_FREEZE_V1.json",
                "--source-freeze-sha256", FREEZE_SHA, "--output", "{OUTPUT}"],
           "artifact_names": list(ARCHIVE_NAMES) + [DELIVERY_NAME],
           "formal_provider_profile": "public-ml-600s-work1g-art32m-v1",
           "source_gate": "SOURCE_ACCEPTED_CONCRETE_TRANSPORT_PENDING",
           "current_installed_profile_and_route_gate_required": True,
           "execution_authorization": "SOURCE_ONLY. Final ROOT concrete RUN and current provider admission required.",
           "aggregate_cgroup_memory_claim": None}
    require({part for part in run["science_argv_template"] if part.startswith("--")} == flags,
            "RUN_FLAGS_MATCH_ORIGINAL_ENTRY")
    run_raw = dump(run)
    payloads = {"science_source/" + n: r for n, r in originals.items()}
    payloads.update({"transport/" + n: r for n, r in transport.items()})
    payloads.update({"prerequisites/" + n: r for n, r in prerequisites.items()})
    payloads["RUN_FREEZE_V1.json"] = run_raw
    require(len(payloads) <= 94 and all(n.isascii() and len(n) <= 240 for n in payloads), "PACKET_NAME_COUNT")
    packet_raw = dump({"schema": "hepta.f64-residual32.public-source-packet.v1",
        "files": [{"path": n, **pin(r), "text": r.decode("utf-8")} for n, r in sorted(payloads.items())]})
    public = transport["PUBLIC_ENTRY.py.in"].decode("utf-8")
    for key, value in {"__PACKET_SHA256__": pin(packet_raw)["sha256"],
                       "__RUN_SHA256__": pin(run_raw)["sha256"],
                       "__PACKET_BASE64_ZLIB__": base64.b64encode(zlib.compress(packet_raw, 9)).decode("ascii")}.items():
        require(public.count(key) == 1, "ONE_TEMPLATE_MARKER")
        public = public.replace(key, value)
    public_raw = public.encode("utf-8")
    ast.parse(public_raw, filename="source.py")
    static_bytes = sum(len(r) for r in payloads.values())
    require(len(public_raw) <= 262144 and len(packet_raw) <= 1048576 and static_bytes <= 786432
            and static_bytes + 1310720 <= CAPS["static_bytes"], "UNCOMPRESSED_STATIC_CAPS")
    out = Path(cfg["bundle_root"])
    require(out.is_absolute() and out.resolve(strict=False) == out and out.parent.is_dir()
            and not out.is_relative_to(source) and not out.is_relative_to(HERE),
            "FRESH_ABSOLUTE_BUNDLE_SEPARATE_FROM_SOURCES")
    out.mkdir(mode=0o700, exist_ok=False)
    state["output"] = out
    outputs = {"source.py": public_raw, "PACKET.json": packet_raw, "RUN_FREEZE_V1.json": run_raw}
    require(type(cfg["account"]) is str and 0 < len(cfg["account"]) <= 80
            and all(c.isalnum() or c in "_-" for c in cfg["account"]), "ACCOUNT_LABEL")
    require(Path(cfg["remote_public_source"]).is_absolute(), "EXPLICIT_REMOTE_PUBLIC_SOURCE")
    base = {"host": "rog", "executable": "/home/qian-qi/.local/bin/hepta-compute",
            "cwd": "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229",
            "cpu_quota_percent": 100, "memory_max_bytes": 536870912, "nice": 10}
    plan_args = ["plan", "--provider", "colab", "--account", cfg["account"], "--accelerator", "cpu",
        "--timeout", "300", "--request-id", REQUEST, "--source", cfg["remote_public_source"],
        "--colab-resource-profile", run["formal_provider_profile"]]
    for name in run["artifact_names"]:
        plan_args.extend(("--artifact", name))
    outputs["PLAN_INVOCATION_V1.json"] = dump({**base, "args": plan_args + ["--json"],
        "idempotency_key": "ndu-f64-residual32-plan-ca8ebade3ce1-v1", "timeout_seconds": 180})
    outputs["EXECUTE_INVOCATION_V1.json"] = dump({**base, "args": ["execute", "--request-id", REQUEST],
        "idempotency_key": "ndu-f64-residual32-execute-ca8ebade3ce1-v1", "timeout_seconds": 600})
    outputs["COLLECT_INVOCATION_V1.json"] = dump({**base,
        "args": ["collect", "--request-id", REQUEST, "--max-bytes", str(CAPS["collect_with_platform_logs_bytes"])],
        "idempotency_key": "ndu-f64-residual32-collect-ca8ebade3ce1-v1", "timeout_seconds": 300})
    require(sum(len(raw) for raw in outputs.values()) <= 4194304, "BUILD_OUTPUT_BYTES")
    for name, raw in outputs.items():
        write_bytes(out, name, raw, 2097152)
    after = {name: pin(body(Path(name))) for name in before}
    require(before == after, "ALL_BUILD_INPUTS_AFTER_EXACT")
    receipt = {"schema": "hepta.f64-residual32.source-only-build.v1", "passed": True,
        "inputs_before": before, "inputs_after": after, "all_originals_unchanged": True,
        "source_payloads": 54, "source_originals": 57, "packet_members": len(payloads),
        "source_python": pin(public_raw), "packet": pin(packet_raw), "run": pin(run_raw),
        "static_payload_bytes": static_bytes, "static_bound_with_reserves": static_bytes + 1310720,
        "outputs": {n: pin(r) for n, r in outputs.items()}, "metadata_ast_only": True,
        "ast_files": ast_files, "candidate_calls": 0, "fixture_calls": 0, "reader_calls": 0,
        "provider_calls": 0, "elapsed_seconds": time.monotonic() - started,
        "current_provider_admission": None, "execution_authorized": False}
    put(out, "BUILD_RECEIPT_V1.json", receipt, 524288)
    print(json.dumps({"passed": True, "source": pin(public_raw), "run": pin(run_raw),
                      "candidate_calls": 0, "provider_calls": 0}, sort_keys=True), flush=True)


def main():
    raise RuntimeError("HISTORICAL_COLAB_BUILDER_DISABLED_USE_RENDER_F64_V2")
    state, failure = {}, Failure()
    try:
        ap = argparse.ArgumentParser()
        for name in ("config", "config-sha256", "transport-freeze-sha256"):
            ap.add_argument("--" + name, required=True)
        build(ap.parse_args(), state)
    except BaseException as error:
        failure.remember("metadata_build", error)
    if failure.primary is not None and "output" in state:
        failure.attempt("metadata_failure_retention", lambda: put(state["output"],
            "BUILD_FAILURE_V1.json", {"passed": False, "candidate_calls": 0,
                                     "provider_calls": 0, **failure.record()}))
    failure.raise_first()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
