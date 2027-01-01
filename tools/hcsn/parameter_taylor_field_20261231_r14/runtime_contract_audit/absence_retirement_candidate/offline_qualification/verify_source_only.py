"""AST, exact-byte and manifest qualification; imports no candidate module."""
import ast
import hashlib
import json
import sys
from pathlib import Path
from offline_common import Run, canonical, decode, digest, need, offline_audit

def identity(domain, value):
    return digest(domain.encode() + b"\0" + canonical(value))

def without(value, key):
    return {k:v for k,v in value.items() if k != key}

def replacements(original, changes):
    value = original
    for change in changes:
        need(value.count(change["from"]) == change["count"], "EXACT_REPLACEMENT_COUNT")
        value = value.replace(change["from"], change["to"])
    return value

def literal(tree, name):
    for item in tree.body:
        if isinstance(item, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name
                                                for t in item.targets):
            return ast.literal_eval(item.value)
    raise ValueError("LITERAL_NOT_FOUND_" + name)

def qualify(run):
    run.inputs()
    prefix = run.prefix
    text = lambda name: run.texts[prefix + name]
    data = lambda name: decode(text(name))
    proposed = {Path(name).name: value for name, value in run.texts.items()
                if name.startswith(prefix + "proposed/")}
    index = data("PACKAGE_INDEX.json")
    run.check("package_index_complete",
        {prefix + row["path"] for row in index["files"]} ==
        {path for path in run.texts if path.startswith(prefix)
         and "/offline_qualification/" not in path and not path.endswith("/PACKAGE_INDEX.json")})
    run.check("package_index_rows_exact", all(
        len(run.texts[prefix + row["path"]].encode()) == row["bytes"]
        and digest(run.texts[prefix + row["path"]].encode()) == row["sha256"]
        for row in index["files"]))
    trees = {}
    for name, body in proposed.items():
        run.tick("candidate_AST_attempts")
        trees[name] = ast.parse(body, filename=name)
        run.tick("candidate_AST_completed")
    run.check("ten_candidate_ASTs", len(trees) == 10)
    transforms = data("HOOK_TRANSFORMS.json")
    original_root = run.manifest["original_root"] + "/"
    rebuilt = {}
    for name in ("hepta_compute_base.py", "hepta_compute_adoption.py", "manage_colab.py"):
        rebuilt[name] = replacements(run.texts[original_root + name],
                                    [row for row in transforms if row["output"] == name])
    run.check("seventeen_hooks_reconstruct_three_sources",
        len(transforms) == 17 and all(rebuilt[name] == proposed[name] for name in rebuilt))
    revision = data("ROUTING_QUARANTINE_TRANSFORMS.json")
    old_dispatcher = text("offline_qualification/fixtures/retirement_dispatcher_325d.py")
    run.check("seven_route_changes_reconstruct_full_source",
        len(revision["transforms"]) == 7
        and digest(old_dispatcher.encode()) == revision["source_from_sha256"]
        and replacements(old_dispatcher, revision["transforms"]) == proposed["retirement_dispatcher.py"]
        and digest(proposed["retirement_dispatcher.py"].encode()) == revision["source_to_sha256"])
    control = data("registration/CONTROL_MANIFEST.candidate.json")
    old_control = data("registration/ORIGINAL_CONTROL_MANIFEST.json")
    run.check("control_domain_identity",
        identity("hepta.colab.control-closure.v1", without(control, "sha256")) == control["sha256"])
    changed_control = {"manage_colab.py", "resource_absence_contract_v1.py",
                       "resource_absence_io_v1.py", "resource_absence_backend_v1.py",
                       "resource_absence_control_v1.py"}
    expected_control = dict(old_control["files"])
    expected_control.update({name:digest(proposed[name].encode()) for name in changed_control})
    run.check("34_control_files_and_29_retained",
        len(control["files"]) == 34 and control["files"] == expected_control
        and sum(name not in changed_control for name in control["files"]) == 29)
    runtime = data("registration/runtime-files.candidate.json")
    old_runtime = data("registration/ORIGINAL_COMPUTE_RUNTIME_FILES.json")
    changed_runtime = {"hepta_compute_base.py", "hepta_compute_adoption.py",
                       "resource_absence_contract_v1.py", "resource_absence_io_v1.py",
                       "resource_absence_router_v1.py"}
    expected_runtime = dict(old_runtime["files"])
    expected_runtime.update({name:digest(proposed[name].encode()) for name in changed_runtime})
    run.check("29_runtime_files_and_24_retained",
        runtime["files"] == expected_runtime and len(runtime["files"]) == 29
        and sum(name not in changed_runtime for name in runtime["files"]) == 24)
    policy = data("registration/scoped-r14-resource-absence-v1.candidate.json")
    run.check("policy_domain_and_control_join",
        identity(policy["schema"], without(policy, "sha256")) == policy["sha256"]
        and policy["control_release"] == control)
    dispatcher_tree = trees["retirement_dispatcher.py"]
    scope = literal(dispatcher_tree, "SCOPE")
    run.check("policy_file_pin",
        literal(dispatcher_tree, "POLICY_SHA") == digest(
            text("registration/scoped-r14-resource-absence-v1.candidate.json").encode()))
    run.check("exact_quarantine_scope",
        policy["scope"] == scope and policy["legacy_identity_quarantine"] == {
            "account":scope["account"],
            "exact_values":[scope["provision_key"],scope["job_id"],scope["request_id"]],
            "legacy_actions":["manage","run"],"effect":"reject_before_legacy_dispatch",
            "active_from":"scoped_entry_activation","current_resource_absence_asserted":False})
    global_text = text("registration/IMMUTABLE_GLOBAL_MAP_ORIGINAL.json")
    global_map = decode(global_text)
    reuse = data("registration/REUSE_MANIFEST.json")
    run.check("global_map_exact_retained_bytes",
        digest(global_text.encode()) == "16a018d9d102060a60e89f18d3b68315778d1d86cca9d40d9bee7176b0cab9d9"
        == policy["retained_release_map_sha256"] == reuse["global_release_map"]["sha256"])
    run.check("original_scientific_registry_identity",
        digest(canonical(global_map["original_routing"]["job_registry"])) ==
        reuse["original_scientific_registry_sha256"])
    run.check("original_observation_identity",
        global_map["observation"]["sha256"] == reuse["original_observation_descriptor"])
    protected = ("base_job_release", "base_job_release_sha256", "python", "python_sha256",
                 "runner_sha256", "schema")
    run.check("original_control_runner_and_interpreter_retained",
        all(control[key] == old_control[key] for key in protected)
        and control["runner_sha256"] == scope["runner_sha256"])
    boot = text("registration/ORIGINAL_BOOTSTRAP.py")
    expected_boot = boot.replace("v24-cpu600-current-contract-282018-v2",
                                "v25-r14-absence-retirement-v1")
    expected_boot = expected_boot.replace('"cpu600_stage_router_v1.py"}',
        '"cpu600_stage_router_v1.py",\n            "resource_absence_contract_v1.py",'
        '"resource_absence_io_v1.py","resource_absence_router_v1.py"}')
    run.check("bootstrap_only_directory_and_required_set",
              expected_boot == proposed["bootstrap_fixed.py"])
    old_launch = reuse["original_launchers"]
    expected_colab = old_launch["colab"]["text"].replace(
        "/home/qian-qi/.hepta-colab-releases/scoped-cpu600-wire-dispatch-v2/science_dispatcher.py",
        "/home/qian-qi/.hepta-colab-releases/scoped-r14-absence-retirement-v1/retirement_dispatcher.py"
    ).replace("5f70b04f3a5f496878cff28299e7c777e5c10323fad2341075526ebfc3f648fe",
              digest(proposed["retirement_dispatcher.py"].encode()))
    run.check("account_launcher_only_entry_and_pin",
              expected_colab == text("registration/hepta-colab-account.candidate.sh"))
    expected_compute = old_launch["compute"]["text"].replace(
        "v24-cpu600-current-contract-282018-v2", "v25-r14-absence-retirement-v1")
    run.check("compute_launcher_only_release_directory",
              expected_compute == text("registration/hepta-compute.candidate.sh"))
    backend = trees["resource_absence_backend_v1.py"]
    forbidden = {"assign","unassign","allocate","execute","execute_code","upload","delete",
                 "interrupt","cancel","remove_kernel","create_kernel"}
    run.check("resource_backend_no_mutation_call",
        not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and node.func.attr in forbidden for node in ast.walk(backend)))
    observe = next(node for node in backend.body if isinstance(node, ast.FunctionDef)
                   and node.name == "observe")
    run.check("three_explicit_resource_read_calls",
        sum(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "call" for node in ast.walk(observe)) == 3)
    controller = trees["resource_absence_control_v1.py"]
    retire = next(node for node in controller.body if isinstance(node, ast.FunctionDef)
                  and node.name == "retire_operation")
    calls = sorted((node.lineno, ast.unparse(node.func)) for node in ast.walk(retire)
                   if isinstance(node, ast.Call))
    observed = [line for line, name in calls if name == "remote.observe"]
    saved = [line for line, name in calls if name == "save_manager"]
    run.check("two_observations_after_first_durable_save",
        len(observed) == 2 and min(saved) < min(observed))
    normal = decode(text("offline_qualification/fixtures/original_normal_reply.json"))["result"]
    run.check("original_fixture_unknown_and_intent_binding",
        normal["state"] == "RECONCILIATION_REQUIRED" and normal["request_id"] == scope["request_id"]
        and normal["adapter_job_id"] == scope["job_id"] and normal["provision_key"] == scope["provision_key"]
        and normal["digest"] == scope["intent_sha256"] == digest(canonical(normal["intent"])))
    state = data("STATUS.json")
    run.check("candidate_not_deployed_and_science_unknown",
        state["deployed"] is False and state["legacy_identity_quarantine_activated"] is False
        and state["original_scientific_state"] == "unknown"
        and state["original_scientific_counts"] is None)
    run.result["candidate_imports"] = 0
    run.result["installed_file_verification_performed"] = False
    run.result["limitations"] = [
        "The retained deployment dependencies are declared and bound, not read from installed paths.",
        "No actual account authorization, provider query, original process observation or runtime activation.",
        "Static source consistency does not establish actual resource absence or historical science."]
    return run.finish(27)

def main():
    run = None
    try:
        run = Run("source_only")
        sys.addaudithook(offline_audit)
        return qualify(run)
    except BaseException as exc:
        if run is None:
            raise
        return run.fail(exc)

if __name__ == "__main__":
    raise SystemExit(main())
