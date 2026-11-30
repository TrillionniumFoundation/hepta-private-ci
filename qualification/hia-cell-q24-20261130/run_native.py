"""Execute the frozen Q24/HIA fixture against the explicit pinned compiler."""
from pathlib import Path
import copy
import hashlib
import json
import os
import platform
import resource
import shutil
import subprocess
import sys
import time
import traceback

from compile_cell_head_hia import (
    M, Q, bound_arguments, compile_head, feature_digest, head_digest,
    layout, reference_row, sha, wire,
)

ROOT = Path(__file__).resolve().parent
TOOLCHAIN = ROOT / "upstream"
PLAN = json.loads((ROOT / "PROTOCOL.json").read_bytes())
START = time.perf_counter()
EVENTS = []


def write(name, value):
    with (ROOT / name).open("xb") as stream:
        stream.write(wire(value) + b"\n")


def command(args, timeout=90):
    started = time.perf_counter()
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                                check=False, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except Exception as error:
        EVENTS.append({"argv": args, "wall_seconds": time.perf_counter() - started,
                       "exception": type(error).__name__, "message": str(error)})
        raise
    EVENTS.append({"argv": args, "wall_seconds": time.perf_counter() - started,
                   "returncode": result.returncode, "stdout": result.stdout,
                   "stderr": result.stderr})
    if result.returncode:
        raise RuntimeError("command failed: " + args[0])
    return result.stdout.strip()


def prepare_toolchain():
    if sys.version_info < (3, 11) or platform.system() != "Linux" or platform.machine() not in {"x86_64", "amd64"}:
        raise RuntimeError("requires Python 3.11+ on Linux x86-64")
    # Do not disable or override installed native-helper routing.
    selectors = sorted(k for k, v in os.environ.items() if k.startswith("HEPTA_HIA_") and v)
    if selectors:
        raise RuntimeError("explicit source experiment refuses mixed installed HIA selectors: " + ",".join(selectors))
    if shutil.disk_usage(ROOT).free < 256 * 1024 * 1024:
        raise RuntimeError("insufficient temporary disk")
    git = shutil.which("git")
    linker = shutil.which("ld")
    if git is None or linker is None:
        raise RuntimeError("git and GNU ld are required")
    TOOLCHAIN.mkdir()
    command([git, "-C", str(TOOLCHAIN), "init", "-q"])
    command([git, "-C", str(TOOLCHAIN), "remote", "add", "origin",
             "https://github.com/" + PLAN["compiler_repository"] + ".git"])
    command([git, "-C", str(TOOLCHAIN), "fetch", "--depth=1", "--filter=blob:none", "origin",
             PLAN["compiler_revision"]], timeout=120)
    command([git, "-C", str(TOOLCHAIN), "sparse-checkout", "init", "--cone"])
    command([git, "-C", str(TOOLCHAIN), "sparse-checkout", "set", "hepta", "docs"])
    command([git, "-C", str(TOOLCHAIN), "checkout", "--detach", "FETCH_HEAD"], timeout=120)
    head = command([git, "-C", str(TOOLCHAIN), "rev-parse", "HEAD"])
    if head != PLAN["compiler_revision"]:
        raise RuntimeError("toolchain commit mismatch")
    if command([git, "-C", str(TOOLCHAIN), "status", "--porcelain=v1", "--untracked-files=no"]):
        raise RuntimeError("toolchain tracked source changed")
    source_files = sorted(p for p in (TOOLCHAIN / "hepta").rglob("*.py") if p.is_file())
    source_files += sorted(p for p in (TOOLCHAIN / "docs").iterdir() if p.is_file())
    pins = {p.relative_to(TOOLCHAIN).as_posix(): sha(p.read_bytes()) for p in source_files}
    write("UPSTREAM_SOURCE_PINS.json", {"commit": head, "files": pins})
    write("ENVIRONMENT.json", {"python": sys.version, "platform": platform.platform(),
                               "git": git, "linker": linker,
                               "native_helper_selectors": selectors,
                               "toolchain_revision": head})
    sys.path.insert(0, str(TOOLCHAIN))
    return git, pins


def make_head(record):
    head = {key: value for key, value in record.items() if key != "encoder_source"}
    head["encoder_digest"] = sha(record["encoder_source"].encode())
    head["input_width"] = PLAN["qualified_width"]
    head["head_digest"] = head_digest(head)
    return head


def batch(head, binding, features):
    return {"encoder_digest": head["encoder_digest"], "generation": head["generation"],
            "cell_ids": [head["cell_id"]], "layout_sha256": binding["layout_sha256"],
            "feature_digest": feature_digest(features), "features_q24": list(features)}


def expect_refusal(name, action, controls):
    try:
        action()
    except ValueError as error:
        controls.append({"name": name, "refused": True, "error": str(error)})
    else:
        controls.append({"name": name, "refused": False})
        raise AssertionError("expected refusal: " + name)


def run():
    git, source_pins = prepare_toolchain()
    from hepta.hia_program import verify_program
    from hepta.hia_program_native import build_program_machine
    from hepta.hia_agent_runner import run_native_batch
    from hepta.hia_agent_contract import SCALAR_WORKLOAD_SCHEMA, OBJECTIVE_SCHEMA, COST_POLICY_SCHEMA

    schema_pins = {name: sha(wire(value)) for name, value in
                   [("SCALAR_WORKLOAD_SCHEMA", SCALAR_WORKLOAD_SCHEMA),
                    ("OBJECTIVE_SCHEMA", OBJECTIVE_SCHEMA), ("COST_POLICY_SCHEMA", COST_POLICY_SCHEMA)]}
    write("CONTRACT_SOURCE_HASHES.json", schema_pins)
    results, builds, controls = {}, {}, []
    heads = {name: make_head(record) for name, record in PLAN["fixtures"].items()}
    compiled = {}
    for name, head in heads.items():
        feature_layout = layout(head["input_width"])
        program, binding = compile_head(head, feature_layout)
        compiled[name] = (program, binding, feature_layout)
        write(name.upper() + "_HEAD.json", head)
        write(name.upper() + "_BINDING.json", binding)
        with (ROOT / (name + ".core.json")).open("xb") as stream:
            stream.write(wire(program))
        checked = verify_program(program)
        if checked.sha256 != binding["canonical_core_sha256"]:
            raise AssertionError("upstream canonical Core identity differs")
        build_log = []
        began = time.perf_counter()
        receipt = build_program_machine(checked, ROOT / (name + ".so"),
                                        kind="shared", linker="ld", command_log=build_log)
        builds[name] = {"receipt": receipt, "command_log": build_log,
                        "compile_wall_seconds": time.perf_counter() - began}
        write(name.upper() + "_BUILD.json", builds[name])

    head = heads["primary"]
    program, binding, feature_layout = compiled["primary"]
    for name in PLAN["compiler_controls"]:
        changed = copy.deepcopy(head)
        changed_layout = copy.deepcopy(feature_layout)
        if name == "changed weight with stale head digest":
            changed["weights_q24"][0] += 1
        elif name == "out-of-range weight with recomputed digest":
            changed["weights_q24"][0] = M + 1
            changed["head_digest"] = head_digest(changed)
        elif name == "unsupported width 4":
            changed["input_width"] = 4
        elif name == "permuted feature layout":
            changed_layout["coordinates"].reverse()
        else:
            raise ValueError("unrecognized frozen compiler control")
        expect_refusal(name, lambda: compile_head(changed, changed_layout), controls)

    features = PLAN["valid_vectors"][0]
    for name in PLAN["binding_controls"]:
        modified = batch(head, binding, features)
        changed_program = copy.deepcopy(program)
        if name == "encoder substitution":
            modified["encoder_digest"] = sha(b"another encoder")
        elif name == "generation substitution":
            modified["generation"] += 1
        elif name == "cell membership substitution":
            modified["cell_ids"] = ["another-cell"]
        elif name == "layout digest substitution":
            modified["layout_sha256"] = sha(b"another layout")
        elif name == "feature digest substitution":
            modified["feature_digest"] = sha(b"another feature")
        elif name == "same digest with changed feature":
            modified["features_q24"][0] += 1
        elif name == "program instruction substitution":
            changed_program["functions"][0]["blocks"][1]["ops"][0]["attrs"]["value"] += 1
        else:
            raise ValueError("unrecognized frozen binding control")
        expect_refusal(name, lambda: bound_arguments(head, feature_layout, changed_program, binding, modified), controls)
    write("REFUSAL_CONTROLS.json", controls)

    scalar_returns = 0
    for name, head in heads.items():
        program, binding, feature_layout = compiled[name]
        vectors = PLAN["valid_vectors"] if name == "primary" else [PLAN["cancellation_vector"]]
        cases = []
        for features in vectors:
            arguments = bound_arguments(head, feature_layout, program, binding, batch(head, binding, features))
            for row in range(head["action_width"] + 2):
                cases.append({"function": "row_" + str(row), "arguments": arguments,
                              "expected": {"status": "returned", "values": [reference_row(head, row, features)]}})
        signatures = {fn["name"]: {"params": [p["type"] for p in fn["params"]], "returns": fn["returns"]}
                      for fn in program["functions"]}
        image = (ROOT / (name + ".so")).read_bytes()
        result = run_native_batch(image, signatures, cases, warmup=PLAN["warmup"],
                                  repetitions=PLAN["repetitions"], timeout_ms=PLAN["native_case_timeout_ms"],
                                  memory_bytes=PLAN["native_memory_bytes"])
        results[name] = {"cases": cases, "native": result}
        write(name.upper() + "_NATIVE.json", results[name])
        if result["status"] != "returned" or not result["termination_confirmed"]:
            raise AssertionError("valid native batch did not return")
        observations = result["report"]["observations"]
        for case, observation in zip(cases, observations):
            if observation["status"] != "returned" or observation["values"] != case["expected"]["values"] or observation["mismatch"]:
                raise AssertionError("native scalar value mismatch")
        scalar_returns += len(cases)

    head = heads["primary"]
    program, binding, feature_layout = compiled["primary"]
    signatures = {fn["name"]: {"params": [p["type"] for p in fn["params"]], "returns": fn["returns"]}
                  for fn in program["functions"]}
    image = (ROOT / "primary.so").read_bytes()
    negative = []
    for case in PLAN["negative_native_cases"]:
        arguments = [int(x) if type(x) is str else x for x in case["arguments"]]
        try:
            reference_row(head, case["row"], arguments)
        except ValueError:
            pass
        else:
            raise AssertionError("frozen negative reference unexpectedly succeeds")
        native_case = {"function": "row_" + str(case["row"]), "arguments": arguments}
        result = run_native_batch(image, signatures, [native_case], warmup=0, repetitions=1,
                                  timeout_ms=PLAN["native_case_timeout_ms"],
                                  memory_bytes=PLAN["native_memory_bytes"])
        negative.append({"name": case["name"], "case": native_case, "native": result})
        write("NEGATIVE_" + str(len(negative)) + ".json", negative[-1])
        if result["status"] != "trapped" or not result["termination_confirmed"]:
            raise AssertionError("negative native case did not trap cleanly")
    if scalar_returns != 51 or len(negative) != 7 or len(controls) != 11:
        raise AssertionError("frozen roster differs")
    if command([git, "-C", str(TOOLCHAIN), "status", "--porcelain=v1", "--untracked-files=no"]):
        raise AssertionError("compiler source changed during execution")
    changed = [name for name, expected in source_pins.items()
               if sha((TOOLCHAIN / name).read_bytes()) != expected]
    if changed:
        raise AssertionError("compiler source map changed")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {"schema": "hepta.research.cell-head-hia-result.v1", "status": "passed",
              "protocol_sha256": sha((ROOT / "PROTOCOL.json").read_bytes()),
              "source_program_sha256": sha((ROOT / "compile_cell_head_hia.py").read_bytes()),
              "runner_sha256": sha(Path(__file__).read_bytes()),
              "exact_scalar_returns": scalar_returns, "native_trap_controls": len(negative),
              "compiler_and_binding_refusals": len(controls),
              "build_count": len(builds), "compiler_revision": PLAN["compiler_revision"],
              "native_backend": PLAN["backend"], "reference_scope": PLAN["reference"],
              "wall_seconds_from_entry": time.perf_counter() - START,
              "self_cpu_seconds": usage.ru_utime + usage.ru_stime,
              "children_cpu_seconds": children.ru_utime + children.ru_stime,
              "maxrss_kib_self": usage.ru_maxrss,
              "unknown_model_and_discovery_costs": None, "external_costs_complete": False,
              "live_installed_mcp_execution": False, "model_training_executed": False,
              "runtime_adoption": False, "end_to_end_learning_benefit_proved": False}
    write("RESULT.json", report)
    print(json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    try:
        run()
    except Exception as error:
        write("FAILURE.json", {"status": "failed", "error_type": type(error).__name__,
                              "error": str(error), "traceback": traceback.format_exc(),
                              "wall_seconds_from_entry": time.perf_counter() - START,
                              "native_execution_may_have_started": any(ROOT.glob("*_BUILD.json")),
                              "runtime_adoption": False})
        raise
    finally:
        write("COMMANDS.json", EVENTS)
        files = {p.name: {"bytes": p.stat().st_size, "sha256": sha(p.read_bytes())}
                 for p in sorted(ROOT.iterdir()) if p.is_file() and p.suffix != ".so"}
        write("MANIFEST.json", {"schema": "hepta.research.cell-head-hia-manifest.v1", "files": files})
