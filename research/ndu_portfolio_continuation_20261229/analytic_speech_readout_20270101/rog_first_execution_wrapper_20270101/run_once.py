"""One create-only invocation of the unchanged 9915839 speech experiment."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import runpy
import signal
import sys
import time
import traceback

NAMES = {"stage.py","run_once.py","runner_common.py","collect_evidence.py","review_result.py",
         "supervisor.py","PLAN.private.json","PRIVATE_INPUT_MANIFEST.json"}
THREAD_KEYS = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS")
LIMITS = dict(science_seconds=450,tree_seconds=540,h_seconds=600,cpus=1,threads=1,
              as_bytes=16*1024**3,memory_max_bytes=2*1024**3,cpu_quota_percent=100,nice=15)


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap(root, expected):
    """Authenticate local helpers before importing or executing any of them."""
    declaration_path = root/"WRAPPER_FREEZE.json"
    if declaration_path.is_symlink() or not declaration_path.is_file():
        raise ValueError("regular wrapper freeze required")
    raw = declaration_path.read_bytes()
    if len(raw)>16384 or pin(raw)["sha256"] != expected:
        raise ValueError("external wrapper identity")
    frozen = json.loads(raw)
    if frozen.get("schema") != "hepta.analytic-readout-wrapper-source.v1" or set(frozen["files"]) != NAMES:
        raise ValueError("complete wrapper namespace")
    for name,item in frozen["files"].items():
        path = root/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 262144:
            raise ValueError("bounded wrapper regular file")
        if pin(path.read_bytes()) != item:
            raise ValueError("wrapper member identity: "+name)
    return raw,frozen


def cgroup_state():
    lines = Path("/proc/self/cgroup").read_text().splitlines()
    groups = [line[3:] for line in lines if line.startswith("0::")]
    if len(groups) != 1:
        raise RuntimeError("one authoritative cgroup v2 membership required")
    group = Path(groups[0])
    if not group.is_absolute() or ".." in group.parts:
        raise RuntimeError("canonical cgroup membership")
    base = Path("/sys/fs/cgroup")
    directory = base/str(group).lstrip("/")
    if not directory.resolve().is_relative_to(base.resolve()):
        raise RuntimeError("cgroup mount containment")
    memory = (directory/"memory.max").read_text().strip()
    cpu = (directory/"cpu.max").read_text().split()
    members = [int(x) for x in (directory/"cgroup.procs").read_text().split()]
    if (memory != str(LIMITS["memory_max_bytes"]) or len(cpu) != 2 or cpu[0] == "max"
            or int(cpu[0]) <= 0 or int(cpu[0]) != int(cpu[1]) or os.getpid() not in members):
        raise RuntimeError("actual aggregate 2 GiB / 100 percent H cgroup required")
    metrics = {}
    for name in ("memory.current","memory.peak","memory.events","cpu.stat","pids.current"):
        path = directory/name
        metrics[name] = path.read_text().strip() if path.is_file() else None
    return dict(cgroup_v2=groups[0],own_pid_in_group=True,memory_max=memory,cpu_max=" ".join(cpu),
                aggregate_cgroup_verified=True,metrics=metrics)


def setup_environment(plan):
    if plan["limits"] != LIMITS or plan["environment"] != dict(python="3.12.3",torch="2.9.1+cpu",numpy="2.3.5"):
        raise ValueError("exact preobserved ROG environment and time/resource limits")
    if Path(sys.executable).absolute() != Path(plan["python"]) or sys.version.split()[0] != plan["environment"]["python"]:
        raise RuntimeError("exact healthy interpreter required; no environment repair")
    if any(importlib.metadata.version(name) != plan["environment"][name] for name in ("torch","numpy")):
        raise RuntimeError("preobserved installed-package metadata changed")
    for key in THREAD_KEYS:
        os.environ[key] = "1"
    os.environ["CUDA_VISIBLE_DEVICES"] = "-1"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    os.environ["PYTHONNOUSERSITE"] = "1"
    for key in ("PYTHONPATH","PYTHONHOME"):
        os.environ.pop(key,None)
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise RuntimeError("one allowed CPU required")
    os.sched_setaffinity(0,allowed[:1])
    inherited = resource.getrlimit(resource.RLIMIT_AS)
    if any(x != resource.RLIM_INFINITY and x < LIMITS["as_bytes"] for x in inherited):
        raise RuntimeError("inherited AS limit below frozen scientific contract")
    resource.setrlimit(resource.RLIMIT_AS,(LIMITS["as_bytes"],)*2)
    if os.getpriority(os.PRIO_PROCESS,0) != LIMITS["nice"]:
        raise RuntimeError("requested nice=15 was not applied")
    return dict(python=sys.version,executable=sys.executable,
        distribution_metadata={name:importlib.metadata.version(name) for name in ("torch","numpy")},
        metadata_is_not_actual_tensor_runtime_validation=True,
        torch_imported_in_wrapper=False,affinity=sorted(os.sched_getaffinity(0)),
        per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),nice=os.getpriority(os.PRIO_PROCESS,0),
        thread_environment={key:os.environ[key] for key in THREAD_KEYS},
        cuda_visible_devices=os.environ["CUDA_VISIBLE_DEVICES"],cgroup=cgroup_state())


def science_command(root, plan):
    from runner_common import ENTRY,INPUT_SHA,FREEZE_SHA
    entry = root/"payload"/"science_repo"/ENTRY
    # The original 450 s guard runs at evidence events. This separate process alarm
    # also bounds a single stalled native call, without changing any frozen source.
    shim = ("import runpy,signal,sys; from pathlib import Path; "
        "entry=sys.argv[1]; sys.argv=sys.argv[1:]; sys.path.insert(0,str(Path(entry).parent)); "
        "signal.signal(signal.SIGALRM,signal.SIG_DFL); signal.alarm(450); "
        "runpy.run_path(entry,run_name='__main__'); signal.alarm(0)")
    argv = [plan["python"],"-I","-B","-c",shim,str(entry),
        "--repo",str(root/"payload"/"science_repo"),"--inputs",plan["input_root"],
        "--manifest-sha256",INPUT_SHA,"--source-freeze",str(root/"payload"/"SOURCE_FREEZE.json"),
        "--source-freeze-sha256",FREEZE_SHA,"--output",str(root/"results"),
        "--expected-python",plan["environment"]["python"],"--expected-torch",plan["environment"]["torch"],
        "--expected-numpy",plan["environment"]["numpy"]]
    return dict(schema="hepta.completion-supervisor-command.v1",argv=argv,deadline_seconds=540,
        stdout=str(root/"scientific.stdout.txt"),stderr=str(root/"scientific.stderr.txt"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wrapper-freeze-sha256",required=True)
    args = parser.parse_args()
    os.umask(0o077)
    root = Path(__file__).absolute().parent
    if root.resolve() != root:
        raise ValueError("run directory symlink forbidden")
    wrapper_raw,wrapper = bootstrap(root,args.wrapper_freeze_sha256)
    sys.path.insert(0,str(root))
    from runner_common import (regular,identity,decode,document,mappings,snapshots,
                               source_expected,SUPERVISOR_SHA,FREEZE_SHA)
    plan = decode(regular(root/"PLAN.private.json"))
    if Path(plan["root"]) != root:
        raise ValueError("reviewed new run directory identity")
    stage = decode(regular(root/"STAGE_RECEIPT.json"))
    if (stage.get("passed") is not True or stage.get("wrapper_freeze_sha256") != args.wrapper_freeze_sha256
            or stage.get("source_freeze_sha256") != FREEZE_SHA or stage.get("scientific_runs") != 0):
        raise ValueError("completed source-only stage required")
    # A failed or interrupted first attempt leaves this marker; this wrapper never
    # reuses the directory or resumes a partially executed scientific invocation.
    document(root/"RUN_STARTED.json",dict(schema="hepta.analytic-readout-once-start.v1",
        wrapper_freeze_sha256=args.wrapper_freeze_sha256,source_freeze_sha256=FREEZE_SHA,
        automatic_scientific_retry=False,prior_cloud_request_replayed=False,process_id=os.getpid()))
    began = time.monotonic()
    failures = []
    original = original_archive = source_mapping = wrapper_mapping = None
    before = after = None
    started = False
    quiescent = True  # No scientific child has been started yet.
    supervision = review = None
    environment_before = None

    def failure(phase, error):
        record = dict(phase=phase,type=type(error).__name__,message=str(error)[:2048],
            traceback=traceback.format_exc()[-8192:],scientific_started=started,
            scientific_quiescent=quiescent,automatic_scientific_retry=False)
        failures.append(record)
        document(root/("WRAPPER_FAILURE_%02d.private.json" % len(failures)),record)

    def observe(label):
        records = {}
        for name,mapping in (("original_inputs",original),("scientific_sources",source_mapping),
                             ("wrapper",wrapper_mapping)):
            observed,ok = snapshots(mapping)
            records[name] = dict(matches_expected=ok,files=observed)
        observed,ok = snapshots({"SOURCE.tar.gz":original_archive})
        records["original_source_archive"] = dict(matches_expected=ok,files=observed)
        expected_names = set(source_mapping)
        actual = set()
        namespace_errors = []
        for p in (root/"payload").rglob("*"):
            if p.is_symlink():
                namespace_errors.append(str(p.relative_to(root/"payload")))
            elif p.is_file():
                actual.add(str(p.relative_to(root/"payload")))
        records["source_namespace"] = dict(matches_expected=actual == expected_names and not namespace_errors,
            missing=sorted(expected_names-actual),unexpected=sorted(actual-expected_names),symlinks=namespace_errors)
        records["matches_expected"] = all(x["matches_expected"] for x in records.values())
        document(root/(label+"_IDENTITIES.json"),records)
        return records

    try:
        if identity(regular(root/"supervisor.py")) != {"bytes":7348,"sha256":SUPERVISOR_SHA}:
            raise ValueError("unchanged reviewed dedicated subreaper required")
        manifest = decode(regular(root/"PRIVATE_INPUT_MANIFEST.json",plan["private_manifest"]))
        original,original_archive = mappings(plan,manifest)
        _,source_pins = source_expected(regular(root/"payload"/"SOURCE_FREEZE.json"))
        source_mapping = {name:(root/"payload"/name,p) for name,p in source_pins.items()}
        wrapper_mapping = {name:(root/name,p) for name,p in wrapper["files"].items()}
        wrapper_mapping["WRAPPER_FREEZE.json"] = (root/"WRAPPER_FREEZE.json",identity(wrapper_raw))
        before = observe("BEFORE")
        if not before["matches_expected"]:
            raise ValueError("pre-run identities failed; scientific invocation forbidden")
        environment_before = setup_environment(plan)
        document(root/"ENVIRONMENT_BEFORE.private.json",environment_before)
        if (root/"results").exists() or (root/"results").is_symlink():
            raise ValueError("scientific Evidence output directory must not yet exist")
        command = science_command(root,plan)
        document(root/"SCIENTIFIC_COMMAND.private.json",command)
        module = runpy.run_path(str(root/"supervisor.py"),run_name="speech_reviewed_subreaper")
        started,quiescent = True,False
        supervision = module["supervise"](command)
        quiescent = supervision.get("complete_tree_quiescent") is True
        document(root/"SCIENTIFIC_SUPERVISION.json",supervision)
        # The frozen supervisor temporarily ignores these signals during cleanup.
        if quiescent:
            for signum in (signal.SIGTERM,signal.SIGINT):
                signal.signal(signum,signal.SIG_DFL)
        if not quiescent:
            raise RuntimeError("scientific tree quiescence unproven; no artifact/log reads permitted")
        if supervision.get("passed") is not True:
            raise RuntimeError("scientific child did not complete normally; original failures retained")
    except BaseException as error:
        failure("prepare_or_science",error)
    if quiescent:
        if all(x is not None for x in (original,original_archive,source_mapping,wrapper_mapping)):
            try:
                after = observe("AFTER")
                document(root/"ENVIRONMENT_AFTER.private.json",dict(cgroup=cgroup_state(),
                    affinity=sorted(os.sched_getaffinity(0)),per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS))))
                if not after["matches_expected"]:
                    raise ValueError("post-run original input/source/wrapper identity changed")
            except BaseException as error:
                failure("post_run_identities_or_environment",error)
        if started and supervision and supervision.get("passed") is True:
            try:
                from review_result import review as inspect_result
                review = inspect_result(root/"results",plan["environment"])
                document(root/"RESULT_REVIEW.json",review)
            except BaseException as error:
                failure("scientific_result_review",error)
    functional = bool(started and quiescent and supervision and supervision.get("passed") is True
        and before and before["matches_expected"] and after and after["matches_expected"]
        and review and review.get("passed") is True and not failures)
    receipt = dict(schema="hepta.analytic-readout-rog-execution.v1",scientific_started=started,
        scientific_tree_quiescent=quiescent,scientific_functionally_completed=functional,
        scientific_status=review["scientific_status"] if review else None,
        scientific_status_unreviewed=review is None,
        selected=review["selected"] if review else None,
        actual_candidate_accepted=review["actual_candidate_accepted"] if review else None,
        actual_gate_rollback=review["actual_gate_rollback"] if review else None,
        speech_development_mse_below_silence=review["speech_development_mse_below_silence"] if review else None,
        no_eligible_and_actual_gate_rollback_are_valid_functional_outcomes=True,
        source_freeze_sha256=FREEZE_SHA,wrapper_freeze_sha256=args.wrapper_freeze_sha256,
        original_input_files=14,scientific_source_files=36,original_input_files_copied=0,
        limits=LIMITS,original_input_and_source_prepost_verified=bool(before and after
            and before["matches_expected"] and after["matches_expected"]),
        process_tree_limit_verified=bool(environment_before and environment_before["cgroup"]["aggregate_cgroup_verified"]),
        scientific_stdout_and_stderr_preserved_in_place=started,
        failed_scientific_work_is_not_assumed_zero=True,failures=len(failures),
        elapsed_before_collection_seconds=time.monotonic()-began,
        wrapper_new_neural_calls=0,wrapper_new_scalar_inverse_solves=0,
        original_frozen_science_only=True,production_adoption_authorized=False,
        automatic_scientific_retry=False,prior_cloud_request_replayed=False,
        collection_separately_reported=True)
    document(root/"RUN_RECEIPT.json",receipt)
    collection = None
    if quiescent:
        try:
            from collect_evidence import collect
            collection = collect(root,plan,scientific_quiescent=True)
        except BaseException as error:
            # A packaging failure never rewrites the scientific outcome or triggers
            # another model run. Original logs, failures and partial files remain.
            document(root/"COLLECTION_FAILURE.private.json",dict(
                schema="hepta.analytic-readout-collection-failure.v1",type=type(error).__name__,
                message=str(error)[:2048],traceback=traceback.format_exc()[-8192:],
                scientific_functionally_completed=functional,originals_retained_in_place=True,
                scientific_retry_performed=False))
    print(json.dumps(dict(scientific_functionally_completed=functional,
        scientific_status=receipt["scientific_status"],scientific_tree_quiescent=quiescent,
        quality=receipt["speech_development_mse_below_silence"],collection_completed=bool(collection)),sort_keys=True))
    return 0 if functional and collection else 1


if __name__ == "__main__":
    raise SystemExit(main())
