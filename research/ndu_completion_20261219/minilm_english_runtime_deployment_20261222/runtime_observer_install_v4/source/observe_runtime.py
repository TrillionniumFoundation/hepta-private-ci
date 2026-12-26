"""Fixed MiniLM runtime observation support; no inference or dependency installation."""
from hashlib import sha256
from pathlib import Path
import json
import os
import stat
import sys
import time
import types
import byte_inputs as io
import rescore_runtime as base

ROOT, SOURCE = io.ROOT, io.SOURCE
OUTPUT = ROOT / "run_v1"
NEED = io.require
QUALIFICATION_ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
SYSTEM_ROOTS = (Path("/usr/lib"), Path("/usr/bin"))
VERSIONS = {"numpy": "2.3.5", "onnxruntime": "1.24.1", "tokenizers": "0.22.1"}
LIMITS = {"host_seconds":300,"work_seconds":240,"final_seconds":280,"child_seconds":180,"memory_max_bytes":4294967296,"cpu_quota_percent":100,"parent_read_bytes":3221225472,"child_read_bytes":268435456,"each_loaded_epoch_read_bytes":2147483648,"each_bootstrap_read_bytes":8388608,"parent_write_bytes":134217728,"child_write_bytes":67108864,"evidence_bytes":67108864,"new_root_disk_bytes":268435456,"free_reserve_bytes":2147483648,"child_stdout_bytes":65536,"child_stderr_bytes":4194304,"owner_attempts":1,"encoder_constructor_attempts":1,"forward_calls":0,"retries":0,"parent_read_calls":131072,"child_read_calls":16384,"each_loaded_epoch_read_calls":16384,"each_bootstrap_opens":36}
PYTHON_PIN = {"bytes": 7477160,
              "sha256": "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"}
FAILED_H = {"job_id": "1a2b2eb629b-d253-30850", "request_digest": "82374d3ac38bc0140ec1a5478b0156c2411592cd359c80899f850ca83124ce4e", "exit_code": 1, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
FAILED_PUBLICATION = "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"
FAILED_ROOT_REVIEW = {"name": "ROOT_REVIEW.json", "blob": "0316cca17a2c515aaa32ccf9d128d045df3605ae", "bytes": 43631, "sha256": "a2a7f95c4729ea76334ab90459a13cafb686f9c998373343882d0b8f2ed92b0c", "path": "research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/staged_acquire_install_ranges_v1/actual_acquire_v1/ROOT_REVIEW.json", "ref": "5d5b9f710dfe17ce27ea3bdb44dd91080b530950"}

REDIRECT_OBSERVER_PIN = {"bytes": 11853, "sha256": "5f557f0b90823550536d0dfa924bc806e42f2793114bb708e831e3c1ee986f15"}
CONFIRMED_MODEL_REDIRECT_HOST = "us.aws.cdn.hf.co"
REDIRECT_H = {"job_id": "1a2b3207848-d253-3115d", "request_digest": "541d33a0d62a38a129042800d659910e4ff6c2dee5fe4a545c7c83ef4170d9bd", "exit_code": 0, "complete": True, "durable": True, "terminal": True, "stdout_eof": True, "stderr_eof": True}
REDIRECT_PUBLICATION = "abc6801e88af4717a32e305a45afd9e8b93d56ea"
REDIRECT_STDOUT_PIN = {"bytes": 3821, "sha256": "7fe119b89b063a6e27feef721034b2fe06e0988c660fc196ac194f7d409e42aa"}
REDIRECT_ROOT_REVIEW = {"name": "ROOT_REVIEW.json", "blob": "7688d38d9455496a449a04e8e36b1f3c35e76b90", "bytes": 959, "sha256": "a5597dd2cf2e6801cbd3787675072f86bcf7095d8d320a2fa38680ad11fa7400", "path": "research/ndu_completion_20261219/minilm_english_runtime_deployment_20261222/redirect_observation_v1/actual_v1/ROOT_REVIEW.json", "ref": "abc6801e88af4717a32e305a45afd9e8b93d56ea"}

def decode(raw):
    def pairs(items):
        value = {}
        for name, item in items:
            NEED(name not in value, "no_duplicate_json_key")
            value[name] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def read_json(path, deadline, pin=None, cap=32 << 20):
    observed, raw, metadata = io.read_file(path, deadline, cap, keep=True)
    NEED(pin is None or observed == pin, "whole_json_pin:" + str(path))
    return decode(raw), {"path": str(path), "pin": observed, "metadata": metadata}


def put(path, value, deadline, cap=32 << 20):
    raw = canonical(value)
    NEED(len(raw) <= cap, "fixed_observation_output_cap")
    start_cleanup = len(io.CLEANUP)
    io.write_new(path, raw)
    pin, checked, metadata = io.read_file(path, deadline, cap, keep=True)
    NEED(checked == raw and pin == {"bytes": len(raw), "sha256": sha256(raw).hexdigest()},
         "complete_created_output_readback")
    NEED(len(io.CLEANUP) == start_cleanup, "late_created_output_cleanup")
    return {"pin": pin, "metadata": metadata}


def fresh(path):
    path = Path(path)
    NEED(path.parent.resolve(strict=True) == path.parent and not os.path.lexists(path),
         "fresh_owned_observation_path:" + str(path))
    path.mkdir(mode=0o700)


def source_snapshot(freeze, freeze_pin, deadline):
    NEED(freeze["schema"] == "hepta.minilm.runtime-observer-freeze.v1"
         and freeze["source_root"] == str(SOURCE)
         and 1 <= len(freeze["files"]) <= 32, "fixed_source_freeze")
    rows = {}
    actual_names = set()
    for directory, dirs, files in os.walk(SOURCE, followlinks=False):
        io.check_time(deadline)
        NEED(len(dirs) + len(files) <= 64, "bounded_source_directory")
        for name in dirs:
            NEED(not (Path(directory) / name).is_symlink(), "ordinary_source_directory")
        for name in files:
            actual_names.add((Path(directory) / name).relative_to(SOURCE).as_posix())
            NEED(len(actual_names) <= 33, "bounded_source_members")
    NEED(actual_names == set(freeze["files"]) | {"SOURCE_FREEZE.json"},
         "complete_fixed_source_members")
    for name, pin in sorted((freeze["files"] | {"SOURCE_FREEZE.json": freeze_pin}).items()):
        io.safe_relative(name)
        actual, _, metadata = io.read_file(SOURCE / name, deadline, 2 << 20)
        NEED(actual == pin, "whole_source_pin:" + name)
        rows[name] = {"pin": actual, "metadata": metadata}
    return rows


def install_v4_evidence(selected, root, result, manifest, values, proofs, deadline, closed_owner):
    producer, output = root / "source_v4", root / "install_v4"
    source_pin = {"bytes": 2893, "sha256":
        "85f168e3bd8174d4003f981695c38409168e27dbb1ef08afe13cb2186713d37e"}
    approved_pin = {"bytes": 14490, "sha256":
        "aa66f5613daf946ee175302ce340dd35cb08dff8e2cca41350e965431b3af195"}
    NEED(selected["source_freeze"] == source_pin and result["auth_pin"] == approved_pin,
         "exact_v4_install_source_and_original_approved_authority")
    frozen, proofs["producer_source_freeze"] = read_json(
        producer / "SOURCE_FREEZE.json", deadline, source_pin, 65536)
    NEED(frozen["schema"] == "hepta.minilm.continued-deployment-source-freeze.v1"
         and frozen["source"] == str(producer) and len(frozen["files"]) == 19
         and result["source_before"] == result["source_after"] == frozen["files"],
         "complete_exact_v4_producer_source_map")
    approved, proofs["producer_authority"] = read_json(
        root / "transport_v4/AUTH.install.json", deadline, approved_pin, 65536)
    NEED(approved["approved"] is True and approved["stage"] == "install"
         and approved["source"] == str(producer) and approved["output"] == str(output)
         and approved["source_freeze"] == source_pin and result["limits"] == approved["limits"],
         "unchanged_v4_offline_install_authority")
    failed, proofs["retained_install_binding"] = read_json(
        producer / "FAILED_INSTALL_BINDING.json", deadline, {
            "bytes": 2713, "sha256":
            "9d9ac17c45a9ec74b8714b6d03efe2e849035fd2e3e0f57a10f700833c3b279b"}, 16384)
    NEED(failed == approved["previous_install_failure"] ==
         selected["retained_install_failure"] and failed["H"]["exit_code"] == 1,
         "original_v3_install_H1_is_retained")
    retained = {key: failed[key] for key in
                ("H", "publication", "Root_review", "result_pin", "manifest_pin", "auth_pin")}
    retained.update(first_error=failed["first_error"], passed=False, commands=0,
        old_artifacts_after=None, fresh_artifacts_reverified=27,
        old_venv_absence_not_inferred=True, current_venv_absent=True,
        complete_evidence_binding=True)
    NEED(result["previous_install_failure"] == retained
         and result["acquisition_source_binding"]["complete"] is True
         and result["acquisition_source_binding"]["source"] == str(root / "source_v3")
         and result["acquisition_source_binding"]["freeze_pin"] ==
             failed["acquisition_source_freeze"], "exact_retained_failure_and_acquisition_epoch")
    # current_venv_absent above records pre-install admission; it is not a claim
    # about the environment now read by this observer.
    files = manifest["files"]
    NEED(type(files) is dict and 1 <= len(files) <= 256, "bounded_complete_install_manifest")
    command_names = [row["name"] for row in result["commands"]]
    required = {"RESULT.json", "INSTALLED_TREE.json", "RESOLVED_INPUTS.json", "WHEEL_CHECKS.json"}
    for name in command_names:
        required.update("commands/" + name + suffix for suffix in
                        (".argv.json", ".stdin.bin", ".stdout.bin", ".stderr.bin", ".receipt.json"))
    NEED(required <= set(files), "all_four_original_command_objects_in_manifest")
    already = {"RESULT.json": "result", "INSTALLED_TREE.json": "installed_tree",
               "RESOLVED_INPUTS.json": "resolved_inputs"}
    parsed, raw_inputs, total = {}, {}, 0
    for relative, expected in sorted(files.items()):
        io.safe_relative(relative)
        NEED(type(expected) is dict and set(expected) == {"bytes", "sha256"}
             and type(expected["bytes"]) is int and 0 <= expected["bytes"] <= 32 << 20,
             "bounded_install_manifest_member")
        total += expected["bytes"]
        NEED(total <= 128 << 20, "whole_install_manifest_total_cap")
        if relative in already:
            NEED(expected == proofs[already[relative]]["pin"], "already_read_install_member_pin")
            continue
        keep = (relative == "WHEEL_CHECKS.json" or relative.endswith((".argv.json", ".receipt.json",
                ".stdin.bin")) or relative == "commands/installed_distribution_inventory.stdout.bin")
        actual, raw, metadata = io.read_file(output / relative, deadline, 32 << 20, keep=keep)
        NEED(actual == expected, "whole_original_install_output:" + relative)
        proofs["install/" + relative] = {"path": str(output / relative),
                                        "pin": actual, "metadata": metadata}
        if relative == "WHEEL_CHECKS.json" or relative.endswith((".argv.json", ".receipt.json")):
            parsed[relative] = decode(raw)
        elif keep:
            raw_inputs[relative] = raw
    checked = parsed["WHEEL_CHECKS.json"]
    NEED(checked == result["wheel_checks"] and len(checked["archives"]) == 21
         and all(row["complete"] is True and row["expected"] == row["actual"]
                 for row in checked["archives"])
         and [row["bootstrap"] for row in checked["archives"]] == [False] * 20 + [True]
         and checked["actual_metadata"]["complete"] is True
         and checked["bootstrap_metadata_complete"] is True,
         "all_twenty_normalized_wheels_and_original_bootstrap_complete")
    resolved = values["resolved_inputs"]["wheels"]
    checks = checked["tag_checks"]
    NEED(len(checks) == len(resolved) == 20, "twenty_actual_v4_tag_checks")
    for item, chosen in zip(checks, resolved):
        NEED(item["filename"] == chosen["filename"] and item["complete"] is True
             and item["filename_tags"] == item["metadata_tags"] and item["runtime_matches"]
             and set(item["runtime_matches"]) <= set(item["filename_tags"]),
             "saved_atomic_tag_equality_and_runtime_intersection")
    pip_check = checked["bootstrap_tag_check"]
    NEED(pip_check["complete"] is True and pip_check["filename_tags"] == pip_check["metadata_tags"]
         and pip_check["runtime_matches"]
         and set(pip_check["runtime_matches"]) <= set(pip_check["filename_tags"]),
         "saved_bootstrap_atomic_tag_compatibility")
    python = str(root / "venv_v1/bin/python")
    argv = [
        ["/usr/bin/python3.14", "-I", "-S", "-B", "-m", "venv", "--copies",
         "--without-scm-ignore-files", str(root / "venv_v1")],
        [python, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
         "install", "--no-index", "--no-cache-dir", "--find-links", str(root / "wheelhouse_v2"),
         "--no-deps", "--only-binary=:all:", "--require-hashes", "--no-compile", "-r",
         str(producer / "requirements-cp314.lock")],
        [python, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "check"],
        [python, "-I", "-B", str(producer / "inspect_minilm_install.py")]]
    versions = {row["name"]: row["version"] for row in resolved}
    versions["pip"] = result["bootstrap_before"]["selected_pip"]["version"]
    expected_stdin = [b"", b"", b"", (json.dumps({"versions": versions},
                                               sort_keys=True) + "\n").encode()]
    for row, expected_argv, stdin in zip(result["commands"], argv, expected_stdin):
        prefix = "commands/" + row["name"]
        receipt, args = parsed[prefix + ".receipt.json"], parsed[prefix + ".argv.json"]
        NEED(row["attempted"] is True and row["receipt"] == receipt
             and row["receipt_pin"] == files[prefix + ".receipt.json"]
             and closed_owner(receipt) and row["argv"] == receipt["argv"] == expected_argv,
             "actual_v4_command_receipt_and_argv_join")
        NEED(raw_inputs[prefix + ".stdin.bin"] == stdin and args == {
            "argv": expected_argv, "cwd": str(producer), "stdin_bytes": len(stdin),
            "stdin_sha256": sha256(stdin).hexdigest(), "environment_values_not_published": True},
             "actual_original_v4_stdin_and_argument_record")
        NEED(receipt["stdout_is_materialized_blob_stream"] is False
             and receipt["retained_log_bytes"] == receipt["observed_bytes"],
             "all_original_command_stream_bytes_retained")
        for stream in ("stdout", "stderr"):
            NEED(files[prefix + "." + stream + ".bin"] == {
                "bytes": receipt["observed_bytes"][stream],
                "sha256": receipt["observed_sha256"][stream]},
                 "original_command_stream_whole_pin:" + stream)
    NEED(decode(raw_inputs["commands/installed_distribution_inventory.stdout.bin"]) ==
         result["installed"], "original_inventory_stdout_is_the_installed_record")


def proof_inputs(auth, deadline):
    selected = auth["deployment"]
    NEED(selected["accepted_by_Root"] is True and selected["H"]["exit_code"] == 0
         and all(selected["H"][k] is True for k in
                 ("complete", "durable", "terminal", "stdout_eof", "stderr_eof"))
         and type(selected["H"]["job_id"]) is str and selected["H"]["job_id"]
         and type(selected["H"]["request_digest"]) is str
         and len(selected["H"]["request_digest"]) == 64,
         "Root_accepted_complete_install_H")
    root = Path(selected["root"])
    NEED(root == Path("/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2")
         and root.resolve(strict=True) == root, "only_named_staged_deployment_root")
    proofs, values = {}, {}
    names = {"result": "RESULT.json", "manifest": "OUTPUT_MANIFEST.json",
             "installed_tree": "INSTALLED_TREE.json", "resolved_inputs": "RESOLVED_INPUTS.json",
             "root_review": "ROOT_REVIEW.json"}
    NEED(set(selected["inputs"]) == set(names), "five_complete_deployment_inputs")
    for role, item in sorted(selected["inputs"].items()):
        path = Path(item["path"])
        NEED(path.is_absolute() and root in path.parents and path.name == names[role]
             and (role == "root_review" or path.parent == root / "install_v4"),
             "fixed_actual_install_member:" + role)
        value, observed = read_json(path, deadline, item["pin"],
                                   65536 if role == "manifest" else 32 << 20)
        values[role], proofs[role] = value, observed
    result, manifest = values["result"], values["manifest"]
    NEED(result["schema"] == "hepta.minilm.continued-deployment-result.v1"
         and result["stage"] == "install" and result["execution_revision"] == 4
         and result["passed"] is True
         and result["first_error"] is None and not result["cleanup_errors"]
         and not result["python_cleanup"] and result["numeric_forward_calls"] ==
             result["inference_library_imports"] == result["training_calls"] == result["retries"] == 0
         and result["new_numeric_epoch_admitted"] is False
         and all(result["phases"].get(k) == "complete" for k in
                 ("admission", "acquisition_inputs", "retained_install_failure",
                   "wheel_metadata", "offline_install", "after")),
         "complete_staged_install_is_not_numerical_qualification")
    NEED(manifest["schema"] == "hepta.minilm.continued-output-manifest.v1"
         and manifest["stage"] == "install"
         and manifest["files"]["RESULT.json"] == proofs["result"]["pin"]
         and manifest["files"]["INSTALLED_TREE.json"] == proofs["installed_tree"]["pin"]
         and manifest["files"]["RESOLVED_INPUTS.json"] == proofs["resolved_inputs"]["pin"],
         "actual_result_inventory_resolution_manifest_join")
    NEED(result["source_before"] == result["source_after"]
         and result["ABI_before"] == result["ABI_after"]
         and result["bootstrap_before"] == result["bootstrap_after"]
         and result["resolve_inputs_before"] == result["resolve_inputs_after"]
         and result["prior_inputs_before"] == result["prior_inputs_after"]
         and result["owner_runtime_before"] == result["owner_runtime_after"]
         and result["artifacts_before"] == result["artifacts_after"]
         and len(result["artifacts_after"]) == 27,
         "complete_staged_input_identity_closure")
    NEED(result["source_freeze"] == selected["source_freeze"]
         and result["resolve_inputs_before"]["RESOLVED_INPUTS.json"] ==
             result["resolved_inputs_pin"] == proofs["resolved_inputs"]["pin"],
         "fixed_deployment_source_and_resolution_join")
    def closed_owner(receipt):
        return (type(receipt) is dict and receipt.get("started") is True
                and receipt.get("passed") is True and receipt.get("returncode") == 0
                and receipt.get("wait_returned") is True and receipt.get("waitpid_ECHILD") is True
                and receipt.get("process_group_absent") is True and receipt.get("cleanup_error") is None
                and receipt.get("first_error") is None
                and receipt.get("schema") == "ndu.owner.cargo-build-command.v3"
                and receipt.get("eof") == {"stdout": True, "stderr": True}
                and receipt.get("linux_subreaper", {}).get("restored") is True
                and receipt.get("linux_subreaper", {}).get("phases", {}).get(
                    "natural", {}).get("complete") is True)
    NEED(type(result["commands"]) is list and [row["name"] for row in result["commands"]] ==
         ["bootstrap_private_venv", "offline_install_fixed_wheels",
          "offline_pip_check", "installed_distribution_inventory"]
         and all(closed_owner(row["receipt"]) for row in result["commands"]),
         "four_current_offline_install_Owners")
    install_v4_evidence(selected, root, result, manifest, values, proofs, deadline, closed_owner)
    predecessors = selected["staged_predecessors"]
    NEED(type(predecessors) is dict and set(predecessors) ==
         {"ort", "failed_acquisition", "continuation", "redirect_observation"},
         "four_explicit_prior_roles_not_a_relabelled25_Owner_success")
    for label, field in (("ort", "ort_binding"), ("failed_acquisition", "previous_acquisition_failure"),
                         ("continuation", "acquisition_binding"),
                         ("redirect_observation", "redirect_observation_binding")):
        chosen, observed = predecessors[label], result[field]
        keys = ({"H", "publication", "Root_review", "stdout_pin", "source_pin", "frozen_host"}
                if label == "redirect_observation" else
                {"H", "publication", "result_pin", "manifest_pin"})
        if label == "continuation":
            keys.add("acquired_inputs_pin")
        NEED(type(chosen) is dict and set(chosen) == keys | {"accepted_by_Root"}
             and chosen["accepted_by_Root"] is True
             and all(chosen[key] == observed[key] for key in keys),
             "Root_selected_actual_prior_role:" + label)
        H = observed["H"]
        required_exit = 1 if label == "failed_acquisition" else 0
        NEED(H["exit_code"] == required_exit
             and all(H[k] is True for k in ("complete", "durable", "terminal"))
             and type(H["job_id"]) is str and H["job_id"]
             and type(H["request_digest"]) is str and len(H["request_digest"]) == 64
             and type(observed["publication"]) is str and len(observed["publication"]) == 40,
             "closed_prior_H_with_its_actual_status:" + label)
    ort, failed = result["ort_binding"], result["previous_acquisition_failure"]
    continued = result["acquisition_binding"]
    NEED(ort["root"] == "/home/qian-qi/.cache/ndu-minilm-ort-acquisition-282018167c22-v3"
         and ort["Owner_closed"] is True and ort["wheel"]["pin"] == {
             "bytes": 17097531, "sha256": "557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13"}
         and failed["H"] == FAILED_H and failed["publication"] == FAILED_PUBLICATION
         and failed["Root_review"] == FAILED_ROOT_REVIEW
         and failed["result_pin"] == {
             "bytes": 380539, "sha256": "61e12817ea9ffe55d2cfdb259a15da72413c2dd0b977b40b84053fff8e4a8bef"}
         and failed["manifest_pin"] == {
             "bytes": 15893, "sha256": "5e116e067341d570fbc8fbe9669ca7ace0746abd8f3d04ecbd6a6503ce1065d6"}
         and failed["passed"] is False and failed["old_attempts"] == 22
         and failed["old_complete_indices"] == list(range(1, 22)) and failed["failed_index"] == 22
         and failed["complete_failure_record"] is True
         and failed["preserved_empty_prefix"]["pin"]["bytes"] == 0
         and len(failed["reusable_objects"]) == 22
         and continued["complete"] is True and continued["closed_Owners"] == 4
         and continued["network_indices"] == list(range(22, 26)) and continued["reused_objects"] == 22
         and continued["previous_failed_H"] == failed["H"],
         "retained_H1_plus_four_new_completion_Owners_are_separate")
    redirect = result["redirect_observation_binding"]
    NEED(redirect["H"] == REDIRECT_H and redirect["publication"] == REDIRECT_PUBLICATION
         and redirect["Root_review"] == REDIRECT_ROOT_REVIEW
         and redirect["stdout_pin"] == REDIRECT_STDOUT_PIN
         and redirect["source_pin"] == REDIRECT_OBSERVER_PIN
         and redirect["frozen_host"] == CONFIRMED_MODEL_REDIRECT_HOST
         and redirect["observed_origin"]["scheme"] == "https"
         and redirect["observed_origin"]["hostname"] == CONFIRMED_MODEL_REDIRECT_HOST
         and redirect["observed_origin"]["effective_port"] == 443
         and redirect["observed_origin"]["download_authorized"] is False
         and redirect["prior_failed_target_known"] is False,
         "same_one_observed_origin_not_historical_target_inference")
    choices, _ = read_json(SOURCE / "WHEEL_INPUTS.json", deadline, cap=65536)
    resolved = values["resolved_inputs"]["wheels"]
    NEED(len(choices["files"]) == len(resolved) == 20, "original_twenty_wheel_count")
    for observed, fixed in zip(resolved, choices["files"]):
        NEED(observed["name"] == fixed["name"] and observed["version"] == fixed["version"]
             and observed["filename"] == fixed["filename"]
             and observed["sha256"] == fixed["published_sha256"],
             "same_twenty_exact_wheel_selection")
    installed = result["installed"]
    NEED(set(installed["distributions"]) == {row["name"] for row in resolved} | {"pip"},
         "twenty_distributions_plus_actual_bootstrap_pip")
    for row in resolved:
        NEED(installed["distributions"][row["name"]]["version"] == row["version"],
             "same_dependency_version:" + row["name"])
    venv = Path(installed["prefix"])
    model = Path(selected["model_directory"])
    NEED(venv.parent == root and venv.name == "venv_v1"
         and venv.resolve(strict=True) == venv
         and model.parent == root and model.name == "model_v2"
         and model.resolve(strict=True) == model,
         "explicit_installed_environment_and_English_model")
    site = Path(installed["site"])
    NEED(site == venv / "lib/python3.14/site-packages"
         and site.resolve(strict=True) == site
         and installed["executable"] == str(venv / "bin/python")
         and installed["complete"] is True and installed["numeric_forward_calls"] == 0,
         "actual_installed_site_and_interpreter")
    for name, version in VERSIONS.items():
        NEED(installed["distributions"][name]["version"] == version,
             "fixed_numeric_distribution_version:" + name)
    NEED(values["installed_tree"]["root"] == str(venv)
         and values["installed_tree"]["complete"] is True,
         "full_original_installed_inventory")
    NEED(values["resolved_inputs"]["schema"] == "hepta.minilm.resolved-wheel-inputs.v1",
         "actual_fixed_resolution_schema")
    return values, proofs, {"root": root, "venv": venv, "site": site, "model": model,
                             "python": venv / "bin/python"}


def installed_snapshot(tree, locations, deadline):
    root, expected = locations["venv"], tree["files"]
    NEED(type(expected) is dict and 1 <= len(expected) <= 20000,
         "bounded_full_installed_inventory")
    actual, total = {}, 0
    def failed(exc):
        raise exc
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=failed):
        dirs.sort()
        io.check_time(deadline)
        for name in list(dirs):
            path = Path(directory) / name
            if path.is_symlink():
                NEED(path == root / "lib64" and os.readlink(path) == "lib"
                     and path.resolve(strict=True) == root / "lib",
                     "only_original_venv_lib64_alias")
                dirs.remove(name)
                actual[path.relative_to(root).as_posix()] = {"kind": "symlink", "target": "lib"}
        for name in sorted(files):
            path = Path(directory) / name
            relative = path.relative_to(root).as_posix()
            NEED(relative in expected and expected[relative]["kind"] == "file",
                 "only_original_installed_file:" + relative)
            pin, _, metadata = io.read_file(path, deadline, 512 << 20)
            actual[relative] = {"kind": "file", "pin": pin, "metadata": metadata}
            total += pin["bytes"]
            NEED(total <= 1 << 30 and len(actual) <= 20000,
                 "bounded_complete_installed_bytes")
    NEED(actual == expected and total == tree["regular_bytes"],
         "all_installed_members_bytes_and_metadata_equal")
    return {"complete": True, "files_and_aliases": len(actual), "regular_bytes": total,
            "full_inventory_canonical_sha256": sha256(canonical(actual)).hexdigest()}


def model_snapshot(model_root, model_source, source_pin, deadline):
    expected = {name: {"bytes": row["bytes"], "sha256": row["sha256"]}
                for name, row in model_source["files"].items()}
    expected["source.json"] = source_pin
    NEED(len(expected) == 7 and model_source["repo"] ==
         "sentence-transformers/all-MiniLM-L6-v2", "seven_original_English_members")
    rows = {}
    for name, pin in sorted(expected.items()):
        io.safe_relative(name)
        actual, raw, metadata = io.read_file(model_root / name, deadline, 32 << 20,
                                             keep=name == "source.json")
        NEED(actual == pin, "full_original_English_model_pin:" + name)
        if name == "source.json":
            NEED(decode(raw) == model_source, "same_English_source_metadata")
        rows[name] = {"pin": actual, "metadata": metadata}
    NEED(sum(x["pin"]["bytes"] for x in rows.values()) <= 24 << 20,
         "fixed_complete_English_model_read_cap")
    return rows


def read_proc(path, cap, deadline):
    stream, primary = None, None
    try:
        stream = open(path, "rb")
        raw = io.read_block(stream, cap + 1, deadline)
        NEED(len(raw) <= cap and io.read_block(stream, 1, deadline) == b"",
             "bounded_complete_proc_read:" + path)
        return raw
    except BaseException as exc:
        primary = exc
        raise
    finally:
        if stream is not None:
            io.close_one(stream, primary)


def cpu_snapshot(deadline):
    raw = read_proc("/proc/cpuinfo", 1 << 20, deadline)
    groups = []
    for block in raw.decode("ascii").strip().split("\n\n"):
        item = {}
        for line in block.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                if key.strip() in ("vendor_id", "cpu family", "model", "stepping", "flags"):
                    item[key.strip()] = value.strip()
        if item:
            NEED(set(item) == {"vendor_id", "cpu family", "model", "stepping", "flags"},
                 "complete_CPU_capability_row")
            item["flags"] = sorted(set(item["flags"].split()))
            NEED("avx2" in item["flags"], "fixed_AVX2_model_requirement")
            if item not in groups:
                groups.append(item)
    NEED(1 <= len(groups) <= 8, "bounded_CPU_capability_groups")
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest(), "capabilities": groups}


def task_snapshot(deadline):
    io.check_time(deadline)
    rows = []
    with os.scandir("/proc/self/task") as entries:
        for entry in entries:
            NEED(entry.name.isdecimal() and len(rows) < 128, "bounded_own_thread_inventory")
            rows.append(int(entry.name))
    return {"pid": os.getpid(), "tids": sorted(rows),
            "scope": "own process only; no claim that all native work is one thread"}


class ObservationEpoch(base.Epoch):
    """Original Reader/maps/loaded-set checks, without the old historical preflight."""
    def __init__(self, source, output, venv, installed, local, python_pin, deadline, final_deadline):
        super().__init__(source, output, {"files": {}}, {}, deadline, final_deadline)
        self.allowed = (source, venv) + SYSTEM_ROOTS
        self.venv, self.installed = venv, installed
        self.expected = dict(local)
        self.expected[sys.executable] = python_pin
        self.obs["mode"] = "current observation; not approved numeric epoch"
        self.obs["historical_epoch_reused"] = False

    def _file(self, name, destination):
        path = Path(name)
        if self.venv in path.parents:
            relative = path.relative_to(self.venv).as_posix()
            row = self.installed.get(relative)
            NEED(type(row) is dict and row.get("kind") == "file"
                 and list(io.stamp(path.lstat())) == row["metadata"],
                 "loaded_private_file_in_complete_install_inventory")
            self.expected[name] = row["pin"]
        return super()._file(name, destination)

    def _modules(self):
        table = dict(sys.modules)
        NEED(len(table) <= base.MODULE_CAP and not any(
            name == "torch" or name.startswith("torch.") for name in table),
            "MiniLM_only_module_catalog")
        rows = {}
        for name, module in sorted(table.items()):
            if name == "__mp_main__":
                main = table.get("__main__")
                NEED(module is main and type(main) is types.ModuleType
                     and vars(main).get("__file__") == str(self.source / "observe_start.py"),
                     "exact_current_observer_main_alias")
                rows[name] = {"kind": "alias", "target": "__main__"}
            else:
                rows[name] = self._module(name, module, table)
        return rows


class Disk:
    def __init__(self):
        self.last_completed_ns = self.last_completed_source = None
        self.samples = []

    def sample(self, root, deadline, strict=False):
        NEED(Path(root) == ROOT and ROOT.resolve(strict=True) == ROOT,
             "only_new_observation_output_root")
        total = entries = 0
        def failed(exc):
            if strict or not isinstance(exc, FileNotFoundError):
                raise exc
        for directory, dirs, names in os.walk(ROOT, followlinks=False, onerror=failed):
            io.check_time(deadline)
            for name in dirs:
                NEED(not (Path(directory) / name).is_symlink(),
                     "ordinary_owned_observation_directory")
            entries += len(dirs)
            for name in names:
                try:
                    st = (Path(directory) / name).lstat()
                except FileNotFoundError:
                    if strict:
                        raise
                    continue
                NEED(stat.S_ISREG(st.st_mode) and st.st_nlink == 1
                     and st.st_uid == os.getuid(), "ordinary_owned_observation_file")
                entries += 1
                total += st.st_size
            NEED(entries <= 512 and total <= 256 << 20, "new_observation_disk_cap")
        fs = os.statvfs(ROOT)
        free = fs.f_bavail * fs.f_frsize
        NEED(free >= 2 << 30, "observation_two_GiB_free_reserve")
        row = {"root": str(ROOT), "complete": True, "bytes": total, "entries": entries, "free": free,
               "completed_ns": time.monotonic_ns(), "strict": strict}
        self.samples.append(row)
        NEED(len(self.samples) <= 64, "bounded_disk_samples")
        self.last_completed_ns, self.last_completed_source = row["completed_ns"], row
        return total

    def report(self):
        return {"samples": self.samples, "logical_cap": 256 << 20,
                "reserve": 2 << 30, "continuous_or_exclusive_free_guarantee": False}


def owner_snapshot(deadline):
    binding, source = read_json(SOURCE / "OWNER_RUNTIME.json", deadline, cap=65536)
    NEED(binding["schema"] == "hepta.minilm.original-owner7-runtime.v1"
         and binding["actual_commit"] == "5dcdc3a2695f03572fd4bc51749ad7dd140c5674"
         and len(binding["files"]) == 15, "original_Owner7_critical_runtime")
    rows = {}
    for name, pin in sorted(binding["files"].items()):
        path = Path(name)
        NEED(path == Path("/usr/bin/python3.14") or Path("/usr/lib") in path.parents,
             "fixed_Owner_runtime_read_scope")
        actual, _, metadata = io.read_file(path, deadline, 32 << 20)
        NEED(actual == pin, "whole_Owner_runtime_pin:" + name)
        rows[name] = {"pin": actual, "metadata": metadata}
    return {"binding": source, "files": rows}


def output_inventory(deadline, include_numeric=True):
    files, total = {}, 0
    def failed(exc):
        raise exc
    for directory, dirs, names in os.walk(OUTPUT, followlinks=False, onerror=failed):
        if Path(directory) == OUTPUT and not include_numeric and "numeric" in dirs:
            dirs.remove("numeric")
        for name in dirs:
            NEED(not (Path(directory) / name).is_symlink(), "ordinary_evidence_directory")
        for name in sorted(names):
            path = Path(directory) / name
            relative = path.relative_to(OUTPUT).as_posix()
            pin, _, _ = io.read_file(path, deadline, 32 << 20)
            total += pin["bytes"]
            NEED(len(files) < 64 and total <= 64 << 20, "complete_evidence_member_cap")
            files[relative] = pin
    return {"schema": "hepta.minilm.runtime-observation-output-manifest.v1",
            "files": files, "total_bytes": total, "complete_inventory": include_numeric}


def read_projection(freeze, freeze_pin, proofs, tree, model_source):
    members = tree["files"]
    NEED(type(members) is dict and 1 <= len(members) <= 20000, "fixed_install_member_count")
    regular = []
    for name, row in members.items():
        io.safe_relative(name)
        NEED(row["kind"] in ("file", "symlink"), "ordinary_install_inventory_kind")
        if row["kind"] == "file":
            NEED(type(row["pin"]["bytes"]) is int and 0 <= row["pin"]["bytes"] <= 512 << 20,
                 "fixed_installed_file_size")
            regular.append(row["pin"]["bytes"])
        else:
            NEED(name == "lib64" and row["target"] == "lib", "one_fixed_install_alias")
    NEED(sum(regular) == tree["regular_bytes"] and 0 <= tree["regular_bytes"] <= 1 << 30,
         "exact_complete_installed_byte_sum")
    source = sum(row["bytes"] for row in freeze["files"].values()) + freeze_pin["bytes"]
    inputs = sum(row["pin"]["bytes"] for row in proofs.values())
    model = sum(row["bytes"] for row in model_source["files"].values()) + freeze[
        "files"]["qualification/memory-cell-v2/MODEL_SOURCE.json"]["bytes"]
    wheel = freeze["files"]["WHEEL_INPUTS.json"]["bytes"]
    # Include EOF requests, both input passes and maximum create/readback payloads.
    child = 2 * (source + inputs + wheel + model) + PYTHON_PIN["bytes"] + (27 << 20) + 65536
    parent = 2 * tree["regular_bytes"] + 2 * (source + inputs + model) + (256 << 20)
    parent_calls = 2 * sum((size + (1 << 20) - 1) // (1 << 20) + 1 for size in regular) + 4096
    NEED(child <= LIMITS["child_read_bytes"] and parent <= LIMITS["parent_read_bytes"]
         and parent_calls <= LIMITS["parent_read_calls"],
         "complete_before_after_read_projection")
    return {"child_byte_reader_upper": child, "parent_byte_reader_upper": parent,
            "parent_byte_reader_call_upper": parent_calls,
            "two_original_loaded_epoch_caps": 2 * base.BYTE_CAP,
            "two_bootstrap_caps": 16 << 20, "constructor_direct_read_cap": 24 << 20,
            "Owner_direct_log_read_cap": (4 << 20) + 65536,
            "aggregate_explicit_read_upper":
                parent + child + 2 * base.BYTE_CAP + (44 << 20) + 65536,
            "physical_page_fault_and_library_internal_IO_not_certified_by_application_counters": True}
