"""New held152 Actions supply/owner contract; old per-call experiment is never run."""
import argparse
import importlib.util
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import create_bytes, create_json, directory, encoded, error, loads, need, pin, read_exact
from exact_setup_python_deploy import EXE, EXE_PIN, deploy_exact_interpreter

REPO = "TrillionniumFoundation/hepta-private-ci"
REF = "refs/heads/research/pft-joint-transport-20261229-9712"
NS = "pft971240-runtime-held-live152-actions-v2"
BASE = "research/pft_stable_transport_20261230_9712"
UPSTREAM = BASE + "/runtime_indexed152_actions_v1r2/source"
MODEL_PACKAGE = BASE + "/runtime_weight_held_live152_acceptance_v2"
HELD_PACKAGE = BASE + "/runtime_weight_held_generation_v2"
HEPTA = BASE + "/runtime_pythia_indexed12_provider_v1/vendor/Hepta"
MODEL_FREEZE = {"bytes": 959, "sha256": "ef75b3cb5322592a181eb0702d2b4509b654f01a2e2e5ddc44365d1bfc8c278f"}
UPSTREAM_FREEZE = {"bytes":3091,"sha256":"523a21440fb0f69267a98c84a3de9d05227b4fbb26e75dcfb1935f27936eece9"}
TOTAL_SECONDS = 1800
ARTIFACT_CAP = 160 << 20
RECEIPT_CAP = 512 << 10
S = None


def import_pinned(name, path):
    need(name not in sys.modules, "FRESH_SOURCE_MODULE")
    spec = importlib.util.spec_from_file_location(name, path)
    need(spec is not None and spec.loader is not None, "SOURCE_MODULE_SPEC")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    need(Path(module.__file__).resolve(strict=True) == path, "IMPORTED_SOURCE_ORIGIN")
    return module


def fixed_relative(root, rel):
    need(type(rel) is str and not Path(rel).is_absolute() and
         ".." not in Path(rel).parts and "\\" not in rel and
         Path(rel).as_posix() == rel, "RELATIVE_CUSTODY_PATH")
    path = root / rel
    need(path.resolve(strict=True).is_relative_to(root), "SOURCE_INSIDE_CHECKOUT")
    return path


def verify_upstream(root, io):
    raw = read_exact(root / "SOURCE_FREEZE_ACTIONS_V1.json", UPSTREAM_FREEZE, io=io)
    f = loads(raw)
    need(f["schema"] == "pft.indexed152-actions.source-freeze.v1" and
         len(f["files"]) == 12 and f["bound_files"] == 12, "ORIGINAL_SUPPLY_ROSTER")
    observed = {"freeze": pin(raw), "files": {}}
    for rel, expected in sorted(f["files"].items()):
        path = fixed_relative(root, rel)
        observed["files"][rel] = pin(read_exact(path, expected, cap=1 << 20, io=io))
    return f, observed


def verify_own(root, expected, io):
    raw = read_exact(root / "SOURCE_FREEZE_ACTIONS_V2.json", expected, cap=65536, io=io)
    f = loads(raw)
    need(f["schema"] == "pft.held152-actions-source-freeze.v2" and f["source_only"] is True,
         "NEW_ACTIONS_FREEZE")
    observed = {"freeze": pin(raw), "files": {}}
    for rel, expected in sorted(f["files"].items()):
        observed["files"][rel] = pin(read_exact(fixed_relative(root, rel), expected,
                                               cap=2 << 20, io=io))
    return observed


def model_phase(argv, env, deadline):
    """Exactly one new model-owner child, while reusing original ownership/custody."""
    need(len(S.RESULT["phases"]) == 6 and not S.OWN.children(), "SIX_SUPPLY_PHASES_ONLY")
    rec = {"name": "held_model", "argv": argv, "start_attempted": False,
        "handle_returned": False, "primary_terminal_received": False,
        "terminal_unknown": False, "wait4": [], "errors": [],
        "limits": {"cpu_seconds": [600, 650], "address_space_bytes": 8 << 30,
                   "per_file_bytes": ARTIFACT_CAP, "poll_cap": 15000},
        "automatic_retry": False}
    S.RESULT["phases"].append(rec)
    outpath, errpath = S.ART / "logs/held_model.stdout", S.ART / "logs/held_model.stderr"
    process = stdout = stderr = None
    begun = time.monotonic()
    try:
        stdout, stderr = outpath.open("xb"), errpath.open("xb")
        S.tick(deadline)
        rec["start_attempted"] = True
        process = subprocess.Popen(argv, cwd=S.SOURCE, stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, env=env, close_fds=True, start_new_session=True,
            preexec_fn=S.constrain_child((600,650), 8 << 30, ARTIFACT_CAP))
        rec.update(handle_returned=True, pid=process.pid)
        last_disk = 0.0
        for _ in range(15000):
            S.tick(deadline)
            waited = os.wait4(process.pid, os.WNOHANG)
            terminal = S.OWN.retain_wait(rec, waited, "whole_model_owner")
            S.tick(deadline)
            need(outpath.stat().st_size <= 2 << 20 and errpath.stat().st_size <= 1 << 20,
                 "MODEL_OWNER_STREAM_CAP")
            S.log_usage()
            now = time.monotonic()
            if now - last_disk >= 1.0:
                rec["disk_last"] = S.disk_usage(deadline)
                last_disk = now
            S.tick(deadline)
            if terminal:
                process.returncode = rec["primary_exit_code"]
                need(not S.OWN.children(), "UNEXPECTED_ADOPTED_CHILD")
                break
            time.sleep(min(0.05, max(0.0, deadline - time.monotonic())))
        else:
            raise RuntimeError("MODEL_OWNER_POLL_CAP")
        need(rec["primary_exit_code"] == 0, "MODEL_OWNER_EXIT")
    except BaseException as exc:
        rec["errors"].append(error(exc, "model_owner_observation"))
    finally:
        try:
            S.OWN.cleanup(rec, process, seconds=5.0)
        except BaseException as exc:
            rec.update(terminal_unknown=True, complete_owned_cost_available=False)
            rec["errors"].append(error(exc, "model_owner_cleanup"))
        for label, stream in (("stdout", stdout), ("stderr", stderr)):
            if stream is not None:
                try:
                    stream.flush(); os.fsync(stream.fileno())
                except BaseException as exc:
                    rec["errors"].append(error(exc, label + "_fsync"))
                finally:
                    try:
                        stream.close()
                    except BaseException as exc:
                        rec["errors"].append(error(exc, label + "_close"))
        rec["wall_seconds_through_cleanup"] = time.monotonic() - begun
        for label, path, cap in (("stdout", outpath, 2 << 20), ("stderr", errpath, 1 << 20)):
            if path.is_file() and not path.is_symlink():
                try:
                    _, rec[label] = S.read(path, cap, keep=False)
                except BaseException as exc:
                    rec["errors"].append(error(exc, label + "_identity"))
        rec["completed"] = bool(not rec["errors"] and not rec.get("cleanup_errors") and
            rec.get("primary_exit_code") == 0 and rec.get("complete_owned_cost_available") and
            not rec["terminal_unknown"])
        S.RESULT["terminal_unknown"] |= rec["terminal_unknown"]
    need(rec["completed"], "MODEL_OWNER_PHASE_FAILED")
    return rec


def main():
    global S
    ap = argparse.ArgumentParser()
    ap.add_argument("--admission", required=True)
    ap.add_argument("--admission-sha256", required=True)
    ap.add_argument("--freeze-sha256", required=True)
    args = ap.parse_args()
    begin = time.monotonic()
    absolute_end = begin + TOTAL_SECONDS
    R = {"schema": "pft.held152-actions.v2", "status": "entered",
        "completed": False, "scientific_completed": False, "scientific_gates_passed": None,
        "terminal_unknown": False, "errors": [], "phases": [], "io": {},
        "source_unchanged": False, "inventory_complete": False,
        "interpreter_deployment": {}, "retries": 0, "model_owner_phase_requested": False,
        "old_scientific_main_called": False, "old_UNKNOWN_replayed": False,
        "setup_python_action_CPU_RSS_download_cost": None}
    own = workspace = out = art = upstream = base = prefix = M = None
    own_before = old_before = model_before = own_pin = admission_pin = None
    alarms = 0

    def on_alarm(signum, frame):
        nonlocal alarms
        alarms += 1
        if alarms > 1:
            os._exit(124)
        raise TimeoutError("ACTIONS_TOTAL_DEADLINE_OR_CPU")

    signal.signal(signal.SIGALRM, on_alarm)
    signal.signal(signal.SIGXCPU, on_alarm)
    signal.setitimer(signal.ITIMER_REAL, TOTAL_SECONDS, 5)
    try:
        need(sys.platform == "linux" and sys.implementation.name == "cpython" and
             platform.python_version() == "3.13.18" and platform.machine() == "x86_64" and
             sys.byteorder == "little" and sys.flags.isolated and sys.flags.no_site and
             sys.flags.dont_write_bytecode, "FIXED_ACTIONS_INTERPRETER")
        need(os.environ.get("GITHUB_REPOSITORY") == REPO and os.environ.get("GITHUB_REF") == REF and
             os.environ.get("GITHUB_EVENT_NAME") == "push" and
             os.environ.get("GITHUB_RUN_ATTEMPT") == "1", "NEW_PUSH_ONLY")
        run_id, head = os.environ.get("GITHUB_RUN_ID",""), os.environ.get("GITHUB_SHA","")
        need(run_id.isascii() and run_id.isdecimal() and 1 <= len(run_id) <= 20 and
             len(head) == 40 and all(c in "0123456789abcdef" for c in head), "ACTIONS_IDS")
        workspace, temp = directory(os.environ["GITHUB_WORKSPACE"]), directory(os.environ["RUNNER_TEMP"])
        own = directory(Path(__file__).resolve().parent.parent)
        need(own.is_relative_to(workspace), "SOURCE_INSIDE_WORKSPACE")
        out = temp / (NS + "-" + run_id)
        out.mkdir(mode=0o700, exist_ok=False)
        art = out / "artifacts"
        art.mkdir(mode=0o700); (art / "logs").mkdir(mode=0o700)
        for name in ("home","tmp","environment"):
            (out / name).mkdir(mode=0o700)
        R["actions"] = {"repository":REPO, "ref":REF, "run_id":run_id,
                        "head_sha":head, "attempt":1, "namespace":NS}
        R["out"] = str(out)
        raw = read_exact(Path(args.admission), cap=65536, io=R["io"])
        admission_pin = pin(raw)
        need(admission_pin["sha256"] == args.admission_sha256, "ROOT_ADMISSION_SHA")
        admission = loads(raw)
        need(admission["schema"] == "pft.held152-actions-admission.v2" and
             admission["root_admitted"] is True and admission["namespace"] == NS and
             admission["model152_authorized"] is True and
             admission["exact_interpreter_permission_change_authorized"] is True and
             admission["no_retry"] is True and
             admission["source_freeze"]["sha256"] == args.freeze_sha256 and
             admission["model_owner_freeze"] == MODEL_FREEZE and
             admission["artifact_bytes"] == ARTIFACT_CAP and
             admission["total_seconds"] == TOTAL_SECONDS, "ROOT_NEW_MODEL_ADMISSION")
        event_raw = read_exact(Path(os.environ["GITHUB_EVENT_PATH"]), cap=1 << 20, io=R["io"])
        event = loads(event_raw)
        need(event["before"] == admission["expected_before"] and event["after"] == head and
             event["ref"] == REF and event["deleted"] is False, "FRESH_PUSH_CAS_BINDING")
        R["admission"] = admission_pin
        create_bytes(art / "ROOT_ACTIONS_ADMISSION.json", raw, 65536, R["io"])
        own_pin = admission["source_freeze"]
        own_before = verify_own(own, own_pin, R["io"])
        R["source_before"] = own_before
        upstream = directory(workspace / UPSTREAM)
        _, old_before = verify_upstream(upstream, R["io"])
        R["supply_source_before"] = old_before
        model_root = directory(workspace / MODEL_PACKAGE)
        held = directory(workspace / HELD_PACKAGE)
        model_freeze_raw = read_exact(model_root / "MODEL152_OWNER_FREEZE_V2.json",
                                     MODEL_FREEZE, io=R["io"])
        model_freeze = loads(model_freeze_raw)
        for rel, expected in model_freeze["files"].items():
            read_exact(fixed_relative(model_root, rel), expected, io=R["io"])
        M = import_pinned("held152_model_owner_definitions", model_root / "source/model_owner_once.py")
        model_before = M.source_state(held, model_root, MODEL_FREEZE, R["io"])
        R["model_source_before"] = model_before
        proof = {}
        for name, item in admission["controls34_evidence"].items():
            proof[name] = {"path": str(fixed_relative(workspace, item["path"])),
                           "identity": item["identity"]}
        R["controls34_evidence"] = M.controls_gate({"controls34_evidence":proof}, R["io"])
        deploy_exact_interpreter(art, R["interpreter_deployment"])
        create_json(art / "INTERPRETER_DEPLOYMENT.json", R["interpreter_deployment"],
                    262144, R["io"])
        base, prefix = EXE, Path(sys.base_prefix).resolve(strict=True)
        R["base_executable_before"] = pin(read_exact(base, EXE_PIN, system=True, io=R["io"]))
        need(prefix.is_dir() and (prefix / "lib").is_dir(), "OFFICIAL_BASE_PREFIX")
        os.umask(0o077)
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
        current_nice = os.getpriority(os.PRIO_PROCESS,0)
        if current_nice < 15:
            os.nice(15-current_nice)
        resource.setrlimit(resource.RLIMIT_CPU,(240,900))
        resource.setrlimit(resource.RLIMIT_AS,(8 << 30,8 << 30))
        resource.setrlimit(resource.RLIMIT_FSIZE,(1 << 30,1 << 30))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_NOFILE,(256,256))
        free = os.statvfs(out).f_bavail * os.statvfs(out).f_frsize
        need(free >= 6 << 30, "SIX_GIB_FREE_DISK_REQUIRED")
        R["free_disk_before"] = {"bytes":free, "reserved":False}
        sys.path.insert(0,str(upstream))
        S = import_pinned("held152_fixed_supply_functions", upstream / "actions_once.py")
        S.OUT, S.ART, S.ROOT = out, art, out/"environment/pft971240-indexed152-exact-env-v1"
        S.ROOT.mkdir(mode=0o700)
        S.RESULT = R
        R["ownership"] = S.OWN.enable()
        osraw, ospin = S.read_os_release(Path("/etc/os-release"),Path("/usr/lib/os-release"))
        osfields = {}
        for line in osraw.decode("utf-8").splitlines():
            k, sep, v = line.partition("=")
            if sep and k in ("ID","VERSION_ID"):
                osfields[k] = v.strip().strip('"')
        need(osfields == {"ID":"ubuntu","VERSION_ID":"24.04"} and
             os.environ.get("RUNNER_OS") == "Linux" and os.environ.get("RUNNER_ARCH") == "X64",
             "OFFICIAL_UBUNTU24_X64")
        R["runner_image"] = {**osfields,"os_release_identity":ospin,
                            "image_binary_attested":False}
        env = S.environment(base,prefix)
        lockraw = read_exact(upstream/"ENVIRONMENT_SUPPLY_LOCK_V1.json",
            {"bytes":S.LOCK_BYTES,"sha256":S.LOCK_SHA},cap=262144,io=R["io"])
        lock = loads(lockraw)
        objects = S.all_objects(lock)
        need(len(objects) == 44 and sum(x["bytes"] for x in objects) == 306218450,
             "EXACT44_SUPPLY")
        R["supply"] = {"objects":44,"declared_bytes":306218450,"wheel_count":39,
                      "source":pin(lockraw),"old_scientific_main_called":False}
        argv = [str(base),"-I","-B","-S",str(upstream/"env_supply_worker.py"),
                "--task-root",str(S.ROOT),"--lock-sha",S.LOCK_SHA,"--lock-bytes",str(S.LOCK_BYTES)]
        at = time.monotonic()
        A = S.phase("A",argv+["--stage","acquire","--deadline",repr(at+585)],
                    env,min(at+600,absolute_end-800),(60,90),512 << 20,200 << 20)
        acquired = S.worker_result("A",A)["acquisition_manifest"]
        at = time.monotonic()
        B = S.phase("B",argv+["--stage","verify","--deadline",repr(at+50),
                    "--acquired-bytes",str(acquired["bytes"]),"--acquired-sha",acquired["sha256"]],
                    env,min(at+60,absolute_end-740),(30,45),512 << 20,1 << 30)
        b = S.worker_result("B",B)
        need(b["all_declared_inputs_unchanged"] is True and b["original_class_gate_passed"] is True and
             b["requirement_parser_controls_passed"] is True and b["tag_parser_controls_passed"] is True and
             b["metadata_roster_controls_passed"] is True and b["requirement_parser"]["version"] == "25.0" and
             b["large_file_content_executed"] is True, "ORIGINAL_SUPPLY_B_GATES")
        install_at = time.monotonic()
        install_end = min(install_at+180,absolute_end-720)
        venv = S.ROOT/"venv"
        bootstrap, bootstrap_pin = S.bootstrap_wheel()
        S.phase("venv",[str(base),"-I","-B","-m","venv","--copies","--without-pip",str(venv)],
                env,install_end-10,(120,150),2 << 30,1 << 30)
        vp = venv/"bin/python"
        pip = [str(vp),"-I","-B","-c",S.PIP_BOOT,str(bootstrap),
               "--isolated","--disable-pip-version-check"]
        S.phase("install",pip+["install","--no-cache-dir","--prefix",str(venv),"--no-index",
            "--find-links",str(S.ROOT/"wheelhouse"),"--require-hashes","--no-deps",
            "--only-binary=:all:","--no-compile","-r",str(upstream/"REQUIREMENTS_LOCK_V1.txt")],
            env,install_end-10,(120,150),2 << 30,1 << 30)
        S.phase("pip_check",pip+["check"],env,install_end-10,(120,150),2 << 30,1 << 30)
        metadata = S.phase("installed",[str(vp),"-I","-B","-S",str(upstream/"actions_metadata.py"),
            "--env-root",str(S.ROOT),"--base-python",str(base),"--base-prefix",str(prefix),
            "--bootstrap-pip",str(bootstrap),"--out",str(S.ROOT/"INSTALLED_METADATA.json"),
            "--lock-sha",S.LOCK_SHA,"--lock-bytes",str(S.LOCK_BYTES)],
            env,install_end-10,(120,150),2 << 30,1 << 30)
        installed = S.worker_result("installed",metadata)
        need(installed["original_five_versions"] == lock["original_software_lock"]["packages"],
             "INSTALLED_ORIGINAL_VERSIONS")
        S.read(bootstrap,8 << 20,bootstrap_pin,False,install_end)
        R["supply_after_install"] = S.hash_objects(lock,install_end)
        R["installation_wall_seconds"] = time.monotonic()-install_at
        R["environment_metadata_passed"] = True
        profile = loads(read_exact(held/"candidate/workers/weight/weight_runtime/PYTHIA_INDEXED12_PROFILE_V1.json",
                                   M.PROFILE_PIN,io=R["io"]))
        binding = {"downloaded_assets":{x["name"]:profile["assets"][x["name"]] for x in lock["assets"]},
                   "checked_out_assets":{n:profile["assets"][n] for n in
                                        ("candidate_rows.bin","geometry.bin","router.so")}}
        assets = S.provision_byte_assets(lock,binding,time.monotonic()+20)
        need(vp.resolve(strict=True) == vp and not vp.is_symlink(), "COPIED_VENV_EXECUTABLE")
        vpin = pin(read_exact(vp,EXE_PIN,system=True,io=R["io"]))
        R["venv_executable_before"] = vpin
        model_admission = {"schema":"pft.held152-owner-admission.v2","authorized":True,
            "mode":"model152","no_retry":True,"worker_package_sha256":M.PACKAGE_DIGEST,
            "owner_freeze":MODEL_FREEZE,"limits":M.LIMITS,
            "session_id":"pft971240-held152-v2-"+run_id,"held_root":str(held),
            "output_root":str(out/"model"),"python":str(vp),"python_pin":vpin,
            "hepta_root":str(directory(workspace/HEPTA)),"assets":assets,
            "assets_pins":profile["assets"],
            "input_roots":[str(workspace/HEPTA),str(S.ROOT/"assets")],
            "controls34_evidence":proof,"external_runtime_generation_authority":False}
        R["input_pre_model"] = M.data_state(model_admission,held,R["io"])
        mp = art/"MODEL152_ADMISSION.json"
        R["model_admission"] = create_json(mp,model_admission,65536,R["io"])
        R["model_owner_phase_requested"] = True
        rec = model_phase([str(vp),"-I","-B",str(model_root/"source/model_owner_once.py"),
                           "--admission",str(mp)], S.indexed_environment(vp,prefix),
                          min(time.monotonic()+710,absolute_end-35))
        ownerraw = read_exact(out/"model/OWNER_RESULT.json",cap=2 << 20,io=R["io"])
        need(ownerraw == read_exact(art/"logs/held_model.stdout",rec["stdout"],
                                   cap=2 << 20,io=R["io"]), "MODEL_OWNER_FILE_STDOUT")
        owner = loads(ownerraw)
        need(owner["schema"] == "pft.held152-owned-execution.v2" and
             owner["accepted_completed_result"] is True and owner["terminal_unknown"] is False and
             owner["errors"] == [] and owner["retention_complete"] is True and
             owner["all_required_completed_evidence_retained"] is True and
             owner["complete_owned_cost_available"] is True and owner["owned_tree_empty"] is True and
             owner["status"] in ("completed_passed_pending_outer_exit",
                                  "completed_negative_pending_outer_exit"),
             "WHOLE_MODEL_OWNER_ACCEPTANCE")
        childraw = read_exact(out/"model/worker/HELD152_RESULT.json",owner["worker_result"],
                              cap=2 << 20,io=R["io"])
        child = loads(childraw)
        need(child["status"] in ("completed_passed","completed_negative") and
             child["scientific_gates_passed"] is owner["scientific_gates_passed"],
             "MODEL_RESULT_BINDING")
        R.update(scientific_completed=True,scientific_gates_passed=child["scientific_gates_passed"],
            scientific_status=child["status"],scientific_counts=child["counts"],
            model_owner=pin(ownerraw),model_result=pin(childraw),
            nested_owner_worker_helper_wait4_not_added_to_phase_CPU=True)
    except BaseException as exc:
        R["errors"].append(error(exc,"new_actions_supply_or_model"))
    finally:
        if out is not None and art is not None:
            try:
                p = out/"model/OWNER_RESULT.json"
                if p.is_file() and not p.is_symlink():
                    partial = loads(read_exact(p,cap=2 << 20,io=R["io"]))
                    R["inner_owner_terminal"] = {"terminal_unknown":partial.get("terminal_unknown"),
                        "start_attempted":partial.get("start_attempted"),
                        "handle_returned":partial.get("handle_returned"),
                        "primary_terminal_received":partial.get("primary_terminal_received")}
                    if partial.get("terminal_unknown") is not False:
                        R["terminal_unknown"] = True
                if S is not None:
                    need(not S.OWN.children(), "FINAL_OWNED_EMPTY")
            except BaseException as exc:
                R["terminal_unknown"] = True
                R["errors"].append(error(exc,"final_inner_terminal"))
            try:
                if own_before is not None:
                    R["source_after"] = verify_own(own,own_pin,R["io"])
                    need(R["source_after"] == own_before, "NEW_SOURCE_CHANGED")
                if old_before is not None:
                    _, R["supply_source_after"] = verify_upstream(upstream,R["io"])
                    need(R["supply_source_after"] == old_before, "OLD_SUPPLY_SOURCE_CHANGED")
                if M is not None and model_before is not None:
                    R["model_source_after"] = M.source_state(held,model_root,MODEL_FREEZE,R["io"])
                    need(R["model_source_after"] == model_before, "HELD_MODEL_SOURCE_CHANGED")
                if base is not None:
                    read_exact(base,EXE_PIN,system=True,io=R["io"])
                R["source_unchanged"] = bool(own_before and old_before and model_before)
            except BaseException as exc:
                R["errors"].append(error(exc,"source_after"))
            if S is not None:
                try:
                    S.archive_owned_output("model",min(time.monotonic()+20,absolute_end-3))
                except BaseException as exc:
                    R["errors"].append(error(exc,"saved_bytes_archive"))
                try:
                    R["artifact_inventory"],size = S.artifact_inventory()
                    need(size+2*RECEIPT_CAP+131072 <= ARTIFACT_CAP, "FINAL_ARTIFACT_RESERVATION")
                    R["artifact_bytes_before_receipt"] = size
                    R["inventory_complete"] = True
                except BaseException as exc:
                    R["errors"].append(error(exc,"artifact_inventory"))
        R["completed"] = bool(R["scientific_completed"] and not R["errors"] and
            not R["terminal_unknown"] and R["source_unchanged"] and R["inventory_complete"] and
            R.get("archive",{}).get("promoted_fsynced") is True and time.monotonic()<absolute_end)
        R["status"] = R.get("scientific_status") if R["completed"] else (
            "UNKNOWN" if R["terminal_unknown"] else "failed_retained_prefix")
        ru = resource.getrusage(resource.RUSAGE_SELF)
        R["actions_owner_prefix"] = {"wall_seconds":time.monotonic()-begin,
            "user_seconds":ru.ru_utime,"system_seconds":ru.ru_stime,"peak_rss_kib":ru.ru_maxrss,
            "excludes_imports_final_write_and_setup_python_action":True}
        R["cost_scope"] = "Seven direct phase wait4s are disjoint; held_model already includes model-owner, worker and waited helper. Inner wait4s are descriptive subsets, not additional CPU."
        R["retention_scope"] = "Known-terminal model directory is archived without data execution. UNKNOWN or failed ZIP may leave partial raw; observed prefix is not complete acceptance."
        raw = encoded(R)
        try:
            need(len(raw)<=RECEIPT_CAP,"ACTIONS_RECEIPT_CAP")
            if art is not None:
                create_bytes(art/"RUN_RECEIPT.json",raw,RECEIPT_CAP)
            sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
        finally:
            signal.setitimer(signal.ITIMER_REAL,0)
    return 0 if R["completed"] and time.monotonic()<absolute_end else 1


if __name__ == "__main__":
    raise SystemExit(main())
