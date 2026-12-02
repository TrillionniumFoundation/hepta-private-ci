"""Transport25 immutable <=1MiB parts of the same frozen input through the official file API.
The prior uncertain25,984,552-byte upload is charged in full. Cumulative payload
upper bound is51,969,104 bytes, within the original64MiB experiment budget.
No SDK, control writer, run-code cap, profile, science source, or weight is edited.
"""
import argparse
import hashlib
import importlib.util
import json
import logging
import os
from pathlib import Path
import re
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
DISPATCHER = Path("/home/qian-qi/.hepta-colab-releases/20261201-manage-control-dispatch-v2/release_dispatcher.py")
DISPATCHER_SHA = "6c94197c4da9211201fbbac3a748804eb37619f7ddf24c475230bc1d95cc4800"
RELEASE = Path("/home/qian-qi/.hepta-colab-releases/20261130-research-resource-profiles-30ec7cd")
SDK_PYTHON = "/home/qian-qi/.hepta-colab-releases/sdk-20261107-d2d977949417/venv/bin/python"
CONTENTS_SHA = "eaf42ca4ab3acf0b3cf1b9709897278948df55f60b08e5b996178d406fc6b3b6"
MANIFEST_SHA = 'a790f33634ce2d7e8f0d55424c739ef9f769a2322830b0e77fa29925035c718f'
ALIAS = "tomas"
PROVISION_KEY = "wsp3fa-babyai-single-row-qual-20261202-v1"
OUT = ROOT/"transport_execution_v1"
CPU0, WALL0 = time.process_time(), time.monotonic()
OWNED = False


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_pinned(path, expected, limit):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("non-regular local input")
    raw = path.read_bytes()
    if len(raw) > limit or sha(raw) != expected:
        raise ValueError("local input identity")
    return raw


def dump(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    if path.read_bytes() != raw:
        raise ValueError("local output readback")


def event(value):
    with (OUT/"EVENTS.jsonl").open("ab") as f:
        f.write((json.dumps(value, sort_keys=True, allow_nan=False)+"\n").encode())
        f.flush()
        os.fsync(f.fileno())


def main():
    global OWNED
    parser = argparse.ArgumentParser()
    parser.add_argument("--expected-profile-sha256", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    args = parser.parse_args()
    if not all(re.fullmatch("[0-9a-f]{64}", x) for x in (args.expected_profile_sha256, args.source_freeze_sha256)):
        raise ValueError("invalid external binding")
    freeze = json.loads(read_pinned(ROOT/"SOURCE_FREEZE.json", args.source_freeze_sha256, 65536))
    for relative, expected in freeze["files"].items():
        path = ROOT/relative
        if path.resolve().parent not in (ROOT.resolve(), (ROOT/"source").resolve()):
            raise ValueError("frozen source escaped root")
        read_pinned(path, expected, 1048576)
    manifest = json.loads(read_pinned(ROOT/"SOURCE_MANIFEST.json", MANIFEST_SHA, 65536))
    assets = manifest["input_assets"]
    if (len(assets) != 25 or [a["index"] for a in assets] != list(range(25))
            or sum(a["bytes"] for a in assets) != 25984552
            or manifest["prior_unknown_upload_charged_bytes"] != 25984552
            or sum(a["bytes"] for a in assets)+manifest["prior_unknown_upload_charged_bytes"] > 67108864):
        raise ValueError("file asset budget")
    for asset in assets:
        if not asset["remote_path"].startswith(manifest["remote_input_prefix"]) or "/" in asset["remote_path"][len(manifest["remote_input_prefix"]):]:
            raise ValueError("file asset namespace")
        path = Path(asset["path"])
        if path.parent != ROOT/"chunks":
            raise ValueError("local asset namespace")
        raw = read_pinned(path, asset["sha256"], 1048576)
        if len(raw) != asset["bytes"]:
            raise ValueError("file asset size")
    parent_binding = manifest["parent_scientific_source_freeze"]
    parent_path = Path(parent_binding["path"])
    parent = json.loads(read_pinned(parent_path, parent_binding["sha256"], 65536))
    if parent_binding["sha256"] != "7bb034e94cc34f961a57577dc6b3899a20101bbd67032428a0d57f0b43a7caa2":
        raise ValueError("parent science freeze identity")
    for name, expected in parent["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("parent science source path")
        read_pinned(parent_path.parent/name, expected, 1048576)
    logical = manifest["logical_input"]
    logical_raw = read_pinned(Path(logical["path"]), logical["sha256"], 67108864)
    reconstructed = b"".join(Path(a["path"]).read_bytes() for a in assets)
    if (reconstructed != logical_raw or len(logical_raw) != 25984552
            or logical["sha256"] != "fb3135de0f2b8c22fd7899f530d6826b8cd4941100f2575165c2bb6a894328f2"
            or logical["manifest_sha256"] != "7ac0b2442cb2d72a699f32a5f38130af4782c46dd9f454e747a9f52a73952cbe"):
        raise ValueError("logical scientific input changed")
    bind_path = parent_path.parent/"cloud_resource_v1/BIND_RECEIPT.json"
    binding = json.loads(read_pinned(bind_path, "385d8a44c683bc6cd45565466baf46fe66414edde7ad785b96d14a7612b85e07", 65536))
    if binding["official"]["profile_hash"] != args.expected_profile_sha256:
        raise ValueError("original qualification binding changed")
    submit_deadline_ms = binding["qualification_submit_deadline_ms"]
    if int(time.time()*1000)+360000 >= submit_deadline_ms:
        raise TimeoutError("not enough original lifecycle window for bounded transfer and submission")

    def check_budget():
        if time.monotonic()-WALL0 >= 300 or int(time.time()*1000) >= submit_deadline_ms:
            raise TimeoutError("fixed transfer/lifecycle deadline")

    read_pinned(DISPATCHER, DISPATCHER_SHA, 131072)
    spec = importlib.util.spec_from_file_location("hepta_verified_dispatcher", DISPATCHER)
    dispatcher = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = dispatcher
    spec.loader.exec_module(dispatcher)
    if sys.flags.isolated != 1 or not sys.dont_write_bytecode or sys.pycache_prefix != "/dev/null":
        raise ValueError("official interpreter isolation flags required")
    commands = []
    plan_homes = []
    for arm in manifest["arms"]:
        command = [ALIAS, "--provision-key", PROVISION_KEY, "run", "submit", "--key", arm["task_key"],
                   "--code-file", arm["driver"]["path"], "--wall-seconds", "1200",
                   "--artifact", arm["artifact"], "--artifact", arm["extra_artifact"]]
        plan = dispatcher.make_plan(command)
        if (plan.release != "research-30ec7cd-20261130" or plan.reason != "verified_key_absent"
                or plan.command[0] != SDK_PYTHON or plan.command[5] != str(RELEASE/"account_launcher.py")
                or sys.executable != SDK_PYTHON):
            raise ValueError("official dispatch identity or prior key conflict")
        commands.append(command)
        plan_homes.append(plan.home)
    # make_plan verifies the current release closure, interpreter, original account
    # ledger and key absence. The official account validator then derives the
    # already-bound profile. No profile, account, ledger or SDK source is edited.
    logging.disable(logging.CRITICAL)
    runtime_dir = "/run/user/"+str(os.getuid())
    os.environ["XDG_RUNTIME_DIR"] = runtime_dir
    os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path="+runtime_dir+"/bus"
    sys.path.insert(0, str(RELEASE))
    import account_launcher
    import hepta_colab
    import colab_cli.contents
    if (Path(account_launcher.__file__).resolve() != RELEASE/"account_launcher.py"
            or Path(hepta_colab.__file__).resolve() != RELEASE/"hepta_colab.py"
            or len(set(plan_homes)) != 1):
        raise ValueError("official module origin or effective user home changed")
    if sha(Path(colab_cli.contents.__file__).read_bytes()) != CONTENTS_SHA:
        raise ValueError("pinned official Contents SDK changed")
    config = dispatcher._json_file(Path(plan_homes[0])/".config/hepta-colab/accounts.json")
    entry = account_launcher.configure(ALIAS, config)
    profile_path, _ = account_launcher.scoped_profile(entry, ALIAS, PROVISION_KEY, "run", commands[0][4:])
    profile = hepta_colab.Profile.load(profile_path)
    if (profile.fingerprint != args.expected_profile_sha256 or profile.max_wall_seconds != 3600
            or profile.max_artifact_bytes != 134217728 or profile.max_output_bytes != 8388608):
        raise ValueError("bound profile or resource contract changed")
    OUT.mkdir(exist_ok=False)
    OWNED = True
    dump(OUT/"INTENT.json", {"schema":"hepta.babyai.single-row.chunked-inputs.intent.v2",
         "source_freeze_sha256":args.source_freeze_sha256, "source_commit":freeze["commit"],
         "helper_sha256":sha(Path(__file__).read_bytes()), "manifest_sha256":MANIFEST_SHA,
         "profile_sha256":profile.fingerprint, "provision_key":PROVISION_KEY, "alias":ALIAS,
         "dispatch_release":"research-30ec7cd-20261130", "dispatcher_sha256":DISPATCHER_SHA,
         "official_contents_sha256":CONTENTS_SHA, "assets":assets,
         "file_upload_api":"OfficialSDKProvider(profile).contents.upload(local_path, remote_path)",
         "control_write_bytes_used":False, "new_allocations":0, "new_submissions":0,
         "new_model_forward_calls":0, "new_optimizer_steps":0})
    check_budget()
    provider = hepta_colab.OfficialSDKProvider(profile)
    check_budget()
    uploaded = []
    with tempfile.TemporaryDirectory(prefix="hepta-wsp-official-input-readback-") as temp:
        local = Path(temp)/"readback.bin"

        def get(remote):
            check_budget()
            provider.contents.download(remote, str(local))
            check_budget()
            if local.stat().st_size > 1048576:
                raise ValueError("input readback cap")
            return local.read_bytes()

        for remote in [a["remote_path"] for a in assets]+[manifest["runtime_anchor"]]:
            try:
                get(remote)
            except FileNotFoundError:
                continue
            raise ValueError("new runtime input name already exists")
        for asset in assets:
            event({"event":"UPLOAD_REQUESTED", "remote_path":asset["remote_path"],
                   "bytes":asset["bytes"], "sha256":asset["sha256"]})
            # Public source files are supported Contents file assets. This does
            # not call the <=64KiB control-message writer or enlarge run code.
            check_budget()
            provider.contents.upload(asset["path"], asset["remote_path"])
            check_budget()
            returned = get(asset["remote_path"])
            if len(returned)!=asset["bytes"] or sha(returned)!=asset["sha256"]:
                raise ValueError("uploaded file full readback mismatch")
            uploaded.append(asset)
            event({"event":"UPLOAD_FULL_READBACK_VERIFIED", "remote_path":asset["remote_path"],
                   "bytes":len(returned), "sha256":sha(returned)})
        for asset in assets:
            returned = get(asset["remote_path"])
            if len(returned)!=asset["bytes"] or sha(returned)!=asset["sha256"]:
                raise ValueError("final input set readback mismatch")
    if hepta_colab.Profile.load(profile_path).fingerprint != profile.fingerprint:
        raise ValueError("profile changed during input transport")
    result = {"schema":"hepta.babyai.single-row.chunked-inputs.result.v2", "status":"PASS",
              "profile_sha256":profile.fingerprint, "input_manifest_sha256":MANIFEST_SHA,
              "source_freeze_sha256":args.source_freeze_sha256,
              "prior_unknown_upload_charged_bytes":25984552,
              "cumulative_upload_upper_bound_bytes":51969104,
              "logical_input_sha256":"fb3135de0f2b8c22fd7899f530d6826b8cd4941100f2575165c2bb6a894328f2",
              "uploaded_file_count":len(uploaded), "uploaded_public_file_bytes":sum(a["bytes"] for a in uploaded),
              "verified_downloaded_public_file_bytes":2*sum(a["bytes"] for a in uploaded),
              "all_file_hashes_readback_twice":True, "input_files":uploaded,
              "CPU_seconds":time.process_time()-CPU0, "wall_seconds":time.monotonic()-WALL0,
              "network_protocol_overhead_bytes":None, "new_model_forward_calls":0, "new_optimizer_steps":0,
              "new_allocations":0, "new_submissions":0, "credential_values_logged":False,
              "timing_scope":"After stdlib imports; interpreter startup excluded.",
              "input_asset_experiment_budget_bytes":67108864,
              "budget_origin":"Original64MiB cumulative experiment budget, including the entire prior uncertain upload; per-file1MiB is this transport selection, not a claimed service limit.",
              "limits_unchanged":{"run_code_bytes":262144,"control_write_bytes":65536,"SDK_file_API":True}}
    dump(OUT/"RESULT.json", result)
    print(json.dumps({k:v for k,v in result.items() if k!="input_files"},sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        # SDK exceptions may include bearer URLs. Record only exception type.
        failure={"status":"FAILED_OR_UNCERTAIN_INPUT_TRANSPORT", "exception_type":type(exc).__name__,
                 "automatic_retry":False, "CPU_seconds":time.process_time()-CPU0,
                 "wall_seconds":time.monotonic()-WALL0, "new_model_forward_calls":0, "new_optimizer_steps":0}
        if OWNED:
            dump(OUT/"FAILURE.json", failure)
        print(json.dumps(failure,sort_keys=True))
        raise SystemExit(2)
