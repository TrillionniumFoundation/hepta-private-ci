"""Check frozen CI source text without importing or executing candidate modules."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parent
CHECKS = []

def check(value, label):
    if not value:
        raise AssertionError(label)
    CHECKS.append(label)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()

def read(name):
    return (ROOT / name).read_bytes()

def functions(raw):
    text = raw.decode()
    lines = text.splitlines(True)
    return {node.name: "".join(lines[min([node.lineno] + [d.lineno for d in node.decorator_list])-1:node.end_lineno])
            for node in ast.parse(text).body
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}

def constants(raw):
    return [node.value for node in ast.walk(ast.parse(raw.decode()))
            if isinstance(node, ast.Constant) and isinstance(node.value, str)]

plan = json.loads(read("PROTOCOL.json"))
capsule_raw = read("SOURCE_CAPSULE.json")
capsule = json.loads(capsule_raw)
check(len(capsule_raw) == 1854379 and sha(capsule_raw) ==
      "f520f2c559bf9a0353d0b3d7e2f202d98a24ad35f22e888afa815619124883d1" and
      blob(capsule_raw) == "2a572144ca739c949b2b40a3da17b5a36ce0c3fe",
      "exact production-parent 49-source capsule bytes/SHA/Git")
check(capsule["base_revision"] == plan["fixed_source_commit"] ==
      "256a033050fbd04d9d1f5143819140c8757b4ec8", "fixed production source")
check(plan["fixed_codex_tree"] == "114778c92adf6716454e1096ef4db56bfb3f51b2",
      "fixed complete Rust tree")
check(len(capsule["files"]) == 49 and len(capsule["before_files"]) == 43,
      "49 complete candidate sources and 43 current production parents")
paths = [r["path"] for r in capsule["files"]]
check(paths == sorted(set(paths)), "candidate canonical unique paths")
parents = {}
for row in capsule["before_files"]:
    raw = row["content"].encode()
    check((len(raw), sha(raw), blob(raw)) ==
          (row["bytes"], row["sha256"], row["git_blob"]), "parent:" + row["path"])
    check(row["path"] not in parents, "unique parent:" + row["path"])
    parents[row["path"]] = {k: row[k] for k in ("bytes", "sha256", "git_blob")}
for row in capsule["files"]:
    raw = row["content"].encode()
    check((len(raw), sha(raw), blob(raw)) ==
          tuple(row["candidate"][k] for k in ("bytes", "sha256", "git_blob")),
          "candidate:" + row["path"])
    check(row["before"] == parents.get(row["path"]), "earliest parent:" + row["path"])
by_path = {r["path"]: r["content"] for r in capsule["files"]}
lock = json.loads(by_path["hia/toolchain.json"])
check(len(lock["modules"]) == len(set(lock["modules"])) == 193,
      "193 distinct modules from actual candidate lock")
check(lock["platform_components"] == ["fd_transfer", "fd_sync"], "two original platform components")
check(lock["revision"] == "dc7c2d68440cc030426054e19665b6f20a85290a" and
      lock["bootstrap_sha256"] == plan["tools"]["HIA_bootstrap_sha256"],
      "official compiler and original strict bootstrap hash")
check(lock["gaussian_pairwise_allocator_profile"] == "libc-calloc-free-v1",
      "original explicit owned allocator profile")
for name in ("gaussian_pairwise_frame", "gaussian_pairwise_forecast"):
    check(lock["entry_profiles"][name] == "borrowed-buffers-u32-v1", "explicit ABI:" + name)

control_names = ["source_guard.py", "prepare_ci.py", "bazel_ci.py", "qualify_ci.py", "launch_ci.py"]
for name in control_names:
    ast.parse(read(name).decode(), filename=name)
    check(True, "Python AST only:" + name)
comparisons = []
for original, new in [
    ("current120_source_guard.py", "source_guard.py"),
    ("current120_qualify_ci.py", "qualify_ci.py"),
    ("current120_launch_ci.py", "launch_ci.py")]:
    a = functions(read("reference/" + original))
    b = functions(read(new))
    row = {"file": new, "unchanged": sorted(k for k in a.keys() & b.keys() if a[k] == b[k]),
           "changed": sorted(k for k in a.keys() & b.keys() if a[k] != b[k]),
           "removed": sorted(a.keys() - b.keys()), "added": sorted(b.keys() - a.keys())}
    comparisons.append(row)
check(len(comparisons[0]["unchanged"]) == 11 and comparisons[0]["changed"] == ["prepare"] and
      not comparisons[0]["added"] and not comparisons[0]["removed"], "11 original source guard functions exact")
check(len(comparisons[1]["unchanged"]) == 23 and
      comparisons[1]["changed"] == ["execute", "main", "monitor"], "23 original qualification functions exact")
critical = ["observer_alarm", "process_stat", "group_snapshot", "exited_without_reap",
            "signal_original_group", "reap_only_after_observed_empty", "cleanup_original", "run"]
check(set(critical) <= set(comparisons[1]["unchanged"]), "all eight held-leader and process-group functions exact")
check(comparisons[2]["unchanged"] == ["bind_command_path"] and not comparisons[2]["changed"],
      "original four-tool PATH handoff function exact")
old_properties = sorted(x for x in constants(read("reference/current120_launch_ci.py")) if x.startswith("--property="))
new_properties = sorted(x for x in constants(read("launch_ci.py")) if x.startswith("--property="))
check(old_properties == new_properties, "original complete systemd finite cgroup properties exact")
check("--property=MemoryMax=12884901888" in new_properties and
      "--property=RuntimeMaxSec=7200" in new_properties and "--property=CPUQuota=200%" in new_properties,
      "12GiB/7200s/200 percent aggregate gate")
check("strip=debuginfo" in plan["commands"]["build_worker"]["argv"] and
      plan["unchanged_product_limits"]["worker_executable_max_bytes"] == 512 * 1024**2 and
      plan["unchanged_product_limits"]["worker_wall_seconds"] == 5 and
      plan["unchanged_product_limits"]["worker_cleanup_seconds"] == 2,
      "ordinary final-bin plus unchanged product limits")

required = json.loads(read("REQUIRED_TESTS.json"))
tests = plan["required_tests"]
check(required["tests"] == tests and len(tests) == 34, "one exact required-34 roster")
identities = {(r["binary_id"], r["name"]) for r in tests}
check(len(identities) == 34 and {r[0] for r in identities} ==
      {"codex-hepta-neuron", "codex-hepta-infer-worker-host"}, "exact two library packages")
group_counts = {key: sum(r["group"] == key for r in tests) for key in sorted({r["group"] for r in tests})}
check(group_counts == {"journal_structural": 11, "worker_original_and_retention": 7,
      "trusted_host_port": 2, "typed_forecast_codec": 6, "typed_forecast_native": 2, "journal_failure_structural": 4, "trusted_original_child_failure": 2},
      "11+7+2+6+2+4+2 required groups")
expected_expression = " | ".join("test(=" + r["name"] + ")" for r in tests)
for name in ("list_selected", "selected_tests"):
    args = plan["commands"][name]["argv"]
    check(args[args.index("-E") + 1] == expected_expression and "--lib" in args,
          "exact required filter:" + name)
check("--retries" in plan["commands"]["selected_tests"]["argv"] and
      plan["commands"]["selected_tests"]["argv"][plan["commands"]["selected_tests"]["argv"].index("--retries")+1] == "0",
      "no nextest retry")
check("--no-fail-fast" not in plan["commands"]["selected_tests"]["argv"],
      "original wrapper owns its existing no-fail-fast option")
check("--no-deps" not in plan["commands"]["metadata"]["argv"],
      "complete original locked Cargo metadata")
check(plan["commands"]["registration_tests"]["argv"][-1] ==
      "test_gaussian_forecast_registration.py", "four actual original registration tests")
check(len(re.findall(r"^    def test_", by_path["hia/tests/test_gaussian_forecast_registration.py"],
                     flags=re.MULTILINE)) == 4, "registration source really has four tests")
all_rust = "\n".join(text for path, text in by_path.items() if path.endswith(".rs"))
for row in tests:
    leaf = row["name"].split("::")[-1]
    check(len(re.findall(r"\b(?:async\s+)?fn\s+" + re.escape(leaf) + r"\s*\(", all_rust)) == 1,
          "required authored function exists once:" + leaf)

workflow = yaml.safe_load(read("gaussian-owner-failure49-gate-20270102.yml"))
check(set(workflow["on"]) == {"push", "workflow_dispatch"}, "only bounded main push and explicit manual dispatch")
check(workflow["on"]["push"] == {"branches": ["main"], "paths": [
      ".github/workflows/gaussian-owner-failure49-gate-20270102.yml",
      "research/cell_system_review_20261231/gaussian_failure_github_r1/**"]},
      "main push matches only this workflow and this new capsule")
check(workflow["on"]["workflow_dispatch"]["inputs"]["expected_control_sha"]["required"] is True
      and workflow["on"]["workflow_dispatch"]["inputs"]["expected_control_sha"]["type"] == "string",
      "manual dispatch requires explicit control SHA")
check(workflow["permissions"] == {"contents": "read"}, "read-only repository permissions")
job = workflow["jobs"]["fixed-source"]
check(job["if"] == "github.run_attempt == 1" and job["runs-on"] == "ubuntu-24.04",
      "new first-attempt Linux CI profile")
check(job["env"]["EXPECTED_CONTROL_SHA"] == "${{ github.event_name == 'push' && github.sha || inputs.expected_control_sha }}" and
      job["env"]["QUALIFICATION_KEY"] == plan["qualification_key"], "root-approved exact control binding")
check(job["timeout-minutes"] == 240 and workflow["concurrency"]["cancel-in-progress"] is False,
      "finite workflow; no concurrent cancellation")
steps = job["steps"]
for step in steps:
    if "uses" in step:
        check(re.fullmatch(r"[^@\s]+@[0-9a-f]{40}", step["uses"]) is not None,
              "action fixed commit:" + step["name"])
check(next(s for s in steps if s["name"] == "Checkout complete fixed production baseline")["with"]["ref"] ==
      plan["fixed_source_commit"], "workflow original source checkout")
check(next(s for s in steps if s["name"] == "Checkout original locked public Hepta compiler")["with"]["ref"] ==
      plan["tools"]["compiler_revision"], "workflow original official compiler checkout")
shell_checks = []
for step in steps:
    if "run" not in step:
        continue
    script = re.sub(r"\$\{\{.*?\}\}", "STATIC_GITHUB_VALUE", step["run"])
    result = subprocess.run(["bash", "-n"], input=script.encode(),
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=5, check=False)
    check(result.returncode == 0, "bash syntax only:" + step["name"])
    shell_checks.append({"name": step["name"], "exit": result.returncode})
check("sysctl" not in read("gaussian-owner-failure49-gate-20270102.yml").decode(),
      "unrelated legacy sandbox setup excluded")
check("secrets." not in read("gaussian-owner-failure49-gate-20270102.yml").decode(),
      "no credentialed remote-cache inputs")
check(plan["source_mutations"]["cargo_lock_change_permitted"] is False and
      plan["source_mutations"]["formal_build_maximum"] == 2,
      "immutable Cargo lock; at most a separately bound formatted HIA rebuild")
check(plan["new_CI_cold_profile"]["products_archive_max_bytes"] == 256*1024**2 and
      plan["new_CI_cold_profile"]["evidence_max_bytes"] == 512*1024**2,
      "finite complete original product/evidence custody")
def identity(name):
    raw = read(name)
    return {"name": name, "bytes": len(raw), "sha256": sha(raw), "git_blob": blob(raw)}

result = {"schema": "hepta.gaussian.owner.ci-static-reconciliation.v1",
          "checked_control_inputs": [identity(name) for name in sorted([
              *control_names, "PROTOCOL.json", "REQUIRED_TESTS.json",
              "gaussian-owner-failure49-gate-20270102.yml", "check_static_ci.py"])],
          "original_reference_inputs": [identity("reference/" + name) for name in sorted([
              "current120_source_guard.py", "current120_qualify_ci.py",
              "current120_launch_ci.py", "current120_workflow.yml",
              "current120_prepare_ci.py", "current120_PROTOCOL.json",
              "current120_MANIFEST.json"])],
          "status": "passed", "checks": len(CHECKS), "labels": CHECKS,
          "function_comparisons": comparisons, "critical_supervisor_functions": critical,
          "systemd_properties": new_properties, "required_groups": group_counts,
          "shell_syntax_checks": shell_checks,
          "original_source_capsule": {"bytes": len(capsule_raw), "sha256": sha(capsule_raw),
                                      "git_blob": blob(capsule_raw)},
          "tools": {"python": sys.version, "PyYAML": yaml.__version__},
          "candidate_imports": 0, "Rust": 0, "formal_HIA": 0, "native": 0,
          "workflow_dispatches": 0, "refs_changed": 0}
raw = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
(ROOT / "STATIC_RECONCILIATION.json").write_bytes(raw)
print(json.dumps({"status": result["status"], "checks": result["checks"],
                  "bytes": len(raw), "sha256": sha(raw),
                  "unchanged_qualification_functions": len(comparisons[1]["unchanged"]),
                  "critical_supervisor_functions": len(critical),
                  "candidate_imports": 0, "Rust_HIA_native": 0, "CI_dispatches": 0}, sort_keys=True))
