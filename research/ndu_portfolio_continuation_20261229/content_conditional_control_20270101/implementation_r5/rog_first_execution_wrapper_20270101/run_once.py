"""One R5 qualification. This wrapper never retries or changes scientific source."""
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

NAMES = {"stage.py","run_once.py","common.py","review_result.py","collect_evidence.py",
         "public_projection.py","supervisor.py","PLAN.private.json","ORIGINAL_CONFIG.private.json"}
THREAD_KEYS = ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS","RAYON_NUM_THREADS")
LIMITS = dict(science_seconds=240,child_seconds=120,tree_seconds=300,h_seconds=360,
              cpus=1,threads=1,as_bytes=16*1024**3,memory_max_bytes=2*1024**3,
              cpu_quota_percent=100,nice=15)


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def bootstrap(root,expected):
    path=root/"WRAPPER_FREEZE.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular wrapper freeze")
    raw=path.read_bytes()
    if len(raw)>16384 or pin(raw)["sha256"]!=expected:
        raise ValueError("external wrapper identity")
    frozen=json.loads(raw)
    if frozen["schema"]!="hepta.content-dominance-wrapper-source.v1" or set(frozen["files"])!=NAMES:
        raise ValueError("exact nine-member wrapper")
    for name,item in frozen["files"].items():
        member=root/name
        if member.is_symlink() or not member.is_file() or member.stat().st_size>262144:
            raise ValueError("regular bounded wrapper member")
        if pin(member.read_bytes())!=item:
            raise ValueError("wrapper member bytes: "+name)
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


def science_command(root,plan):
    from common import ENTRY,FREEZE_SHA
    entry=root/"source"/ENTRY
    # The unchanged scientific entry owns the original 240-second SIGALRM,
    # 120-second child alarms and child waits capped by the parent's remainder.
    # The separate subreaper enforces 300 seconds for the entire descendant tree.
    shim=("import runpy,sys; from pathlib import Path; entry=sys.argv[1]; "
          "sys.argv=sys.argv[1:]; sys.path.insert(0,str(Path(entry).parent)); "
          "runpy.run_path(entry,run_name='__main__')")
    argv=[plan["python"],"-I","-B","-c",shim,str(entry),"--mode","full",
          "--freeze-sha256",FREEZE_SHA,"--inputs",str(root/"private_inputs"),
          "--output",str(root/"results")]
    return dict(schema="hepta.completion-supervisor-command.v1",argv=argv,deadline_seconds=300,
        stdout=str(root/"scientific.stdout.log"),stderr=str(root/"scientific.stderr.log"))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--wrapper-freeze-sha256",required=True)
    args=parser.parse_args()
    os.umask(0o077)
    root=Path(__file__).absolute().parent
    if root.resolve()!=root:
        raise ValueError("dedicated nonsymlink run directory")
    wrapper_raw,wrapper=bootstrap(root,args.wrapper_freeze_sha256)
    sys.path.insert(0,str(root))
    from common import (read,write,decoded,identity,mappings,snapshots,source_pins,exact_namespace,
                        CONFIG_SHA,SPEC,SPEC_PIN,FREEZE_SHA,SUPERVISOR_SHA)
    plan=decoded(read(root/"PLAN.private.json"))
    if Path(plan["root"])!=root:
        raise ValueError("fixed new directory identity")
    stage=decoded(read(root/"STAGE_RECEIPT.json"))
    if (stage.get("passed") is not True or stage.get("wrapper_freeze_sha256")!=args.wrapper_freeze_sha256
            or stage.get("scientific_freeze_sha256")!=FREEZE_SHA
            or stage.get("source_files")!=116 or stage.get("input_copies")!=17
            or stage.get("scientific_runs")!=0):
        raise ValueError("completed exact source-only stage required")
    write(root/"RUN_STARTED.json",dict(schema="hepta.content-dominance-once-start.v1",
        wrapper_freeze_sha256=args.wrapper_freeze_sha256,scientific_freeze_sha256=FREEZE_SHA,
        automatic_scientific_retry=False,prior_R4_or_cloud_run_replayed=False,process_id=os.getpid()))
    began=time.monotonic()
    failures=[]
    original=copied=source_mapping=wrapper_mapping=None
    before=after=environment_before=supervision=review=None
    started=False
    quiescent=True

    def failure(phase,error):
        row=dict(phase=phase,type=type(error).__name__,message=str(error)[:2048],
            traceback=traceback.format_exc()[-8192:],scientific_started=started,
            scientific_quiescent=quiescent,automatic_scientific_retry=False)
        failures.append(row)
        write(root/("WRAPPER_FAILURE_%02d.private.json"%len(failures)),row)

    def observe(label):
        result={}
        for name,mapping in (("original_inputs",original),("copied_inputs",copied),
                             ("scientific_sources",source_mapping),("wrapper",wrapper_mapping)):
            seen,ok=snapshots(mapping)
            result[name]=dict(matches_expected=ok,files=seen)
        seen,ok=snapshots({"SOURCE.tar.gz":(root/"SOURCE.tar.gz",plan["source_archive"])})
        result["assembled_source_archive"]=dict(matches_expected=ok,files=seen)
        result["source_namespace"]=exact_namespace(root/"source",source_mapping)
        result["copied_input_namespace"]=exact_namespace(root/"private_inputs",copied)
        result["matches_expected"]=all(r["matches_expected"] for r in result.values())
        write(root/(label+"_IDENTITIES.json"),result)
        return result

    try:
        if identity(read(root/"supervisor.py"))!=dict(bytes=7348,sha256=SUPERVISOR_SHA):
            raise ValueError("unchanged original subreaper")
        config=decoded(read(root/"ORIGINAL_CONFIG.private.json",dict(bytes=3662,sha256=CONFIG_SHA)))
        spec=decoded(read(root/"source"/SPEC,SPEC_PIN))
        original=mappings(plan,config,spec)
        copied={name:(root/"private_inputs"/name,pin) for name,pin in spec["files"].items()}
        _,expected=source_pins(read(root/"source"/"SOURCE_FREEZE.json"))
        source_mapping={name:(root/"source"/name,pin) for name,pin in expected.items()}
        wrapper_mapping={name:(root/name,pin) for name,pin in wrapper["files"].items()}
        wrapper_mapping["WRAPPER_FREEZE.json"]=(root/"WRAPPER_FREEZE.json",identity(wrapper_raw))
        before=observe("BEFORE")
        if not before["matches_expected"]:
            raise ValueError("pre-run identities failed; science forbidden")
        environment_before=setup_environment(plan)
        write(root/"ENVIRONMENT_BEFORE.private.json",environment_before)
        if (root/"results").exists() or (root/"results").is_symlink():
            raise ValueError("science result directory must not already exist")
        command=science_command(root,plan)
        write(root/"SCIENTIFIC_COMMAND.private.json",command)
        module=runpy.run_path(str(root/"supervisor.py"),run_name="r5_reviewed_subreaper")
        started,quiescent=True,False
        supervision=module["supervise"](command)
        quiescent=supervision.get("complete_tree_quiescent") is True
        write(root/"SCIENTIFIC_SUPERVISION.json",supervision)
        if quiescent:
            for signum in (signal.SIGTERM,signal.SIGINT):
                signal.signal(signum,signal.SIG_DFL)
        if not quiescent:
            raise RuntimeError("ECHILD unproven; no scientific artifact or log reads")
        if supervision.get("passed") is not True:
            raise RuntimeError("R5 science did not complete normally; retain all failures")
    except BaseException as error:
        failure("prepare_or_science",error)
    if quiescent:
        if all(x is not None for x in (original,copied,source_mapping,wrapper_mapping)):
            try:
                after=observe("AFTER")
                write(root/"ENVIRONMENT_AFTER.private.json",dict(cgroup=cgroup_state(),
                    affinity=sorted(os.sched_getaffinity(0)),
                    per_process_rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS))))
                if not after["matches_expected"]:
                    raise ValueError("post-run source, original/copy input or wrapper identity changed")
            except BaseException as error:
                failure("post_run_identities_or_environment",error)
        if started and supervision and supervision.get("passed") is True:
            try:
                from review_result import review as readback
                review=readback(root/"results",plan)
                write(root/"RESULT_REVIEW.json",review)
            except BaseException as error:
                failure("scientific_result_readback",error)
    functional=bool(started and quiescent and supervision and supervision.get("passed") is True
        and before and before["matches_expected"] and after and after["matches_expected"]
        and review and review.get("passed") is True and not failures)
    receipt=dict(schema="hepta.content-dominance-rog-execution.v1",
        scientific_started=started,scientific_tree_quiescent=quiescent,
        scientific_functionally_completed=functional,scientific_result_reviewed=review is not None,
        scientific_freeze_sha256=FREEZE_SHA,wrapper_freeze_sha256=args.wrapper_freeze_sha256,
        scientific_source_files=116,original_input_files=17,copied_input_files=17,
        original_copy_source_and_wrapper_prepost_verified=bool(before and after
            and before["matches_expected"] and after["matches_expected"]),
        actual_cgroup_limit_verified=bool(environment_before and environment_before["cgroup"]["aggregate_cgroup_verified"]),
        limits=LIMITS,failures=len(failures),elapsed_before_collection_seconds=time.monotonic()-began,
        failed_scientific_work_not_assumed_zero=True,
        completed_roots=review["completed_roots"] if review else None,
        residual_evaluations=review["residual_evaluations"] if review else None,
        actual_physical=review["actual_physical"] if review else None,
        wrapper_new_model_calls=0,wrapper_new_inverse_solves=0,
        model_quality_improvement_claim=False,production_adoption_authorized=False,
        collection_separately_reported=True,automatic_scientific_retry=False,
        prior_R4_or_cloud_run_replayed=False)
    write(root/"RUN_RECEIPT.json",receipt)
    collection=None
    if quiescent:
        try:
            from collect_evidence import collect
            collection=collect(root,plan,scientific_quiescent=True)
        except BaseException as error:
            write(root/"COLLECTION_FAILURE.private.json",dict(
                schema="hepta.r5.collection-failure.v1",type=type(error).__name__,
                message=str(error)[:2048],traceback=traceback.format_exc()[-8192:],
                scientific_functionally_completed=functional,originals_retained_in_place=True,
                scientific_retry_performed=False))
    print(json.dumps(dict(scientific_functionally_completed=functional,
        scientific_tree_quiescent=quiescent,collection_completed=bool(collection),
        model_quality_improvement_claim=False),sort_keys=True))
    return 0 if functional and collection else 1


if __name__=="__main__":
    raise SystemExit(main())
