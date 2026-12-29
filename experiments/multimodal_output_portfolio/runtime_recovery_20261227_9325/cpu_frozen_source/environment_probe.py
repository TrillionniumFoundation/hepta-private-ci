"""Qualify the recovered runtime for the already fixed cohort; zero model imports."""
import argparse
import os
from pathlib import Path
import re
import resource
import time
import traceback
from cpu_environment import observe, source_gate
from gpu_io import Work, canonical, descriptor, need, parse, stable, write


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source-manifest-sha256',required=True)
    parser.add_argument('--output',required=True);args=parser.parse_args()
    source=Path(__file__).resolve().parent;out=Path(args.output)
    need(out.is_absolute() and out.resolve()==out,'Owned canonical probe output')
    out.mkdir(mode=0o700,exist_ok=False);work=Work(90);error=None;result=None
    try:
        job=os.environ.get('HEPTA_RUNTIME_JOB_ID')
        need(type(job) is str and re.fullmatch('[0-9a-f]{1,32}-[0-9a-f]{1,8}-[0-9a-f]{1,16}',job),'Actual normal identity')
        before=source_gate(source,args.source_manifest_sha256)
        write(out/'SOURCE_BEFORE.json',canonical(before))
        requirement_raw=stable(source/'ENVIRONMENT_REQUIREMENT.json',65536)
        environment=observe(parse(requirement_raw),work.check)
        write(out/'ENVIRONMENT.original.json',canonical(environment))
        from fresh_model_admission import asset_identity, parse as model_parse
        plan=parse(stable(source/'CPU_PLAN.json',65536))
        api_raw=stable(source/'MODEL_API.original.json',1<<20)
        assets=asset_identity(Path(plan['model_root']),model_parse(api_raw),work.check)
        result={'schema':'ndu.cpu28.environment-ready.v1','passed':True,'backend':'desktop-cpu-f32',
            'normal_job':job,'source_manifest_sha256':args.source_manifest_sha256,
            'environment_requirement':descriptor(requirement_raw),'environment':environment,
            'model_api':descriptor(api_raw),'model_root':plan['model_root'],'assets':assets,
            'actual_environment_sources':11,'model_loads':0,'foundation_forwards':0,
            'target_or_media_reads':0,'cuda_initializations':0,'downloads':0}
        write(out/'RESULT.json',canonical(result))
    except BaseException as exc:error={'type':type(exc).__name__,'message':str(exc),'traceback':traceback.format_exc()}
    failures=[]
    try:write(out/'SOURCE_AFTER.json',canonical(source_gate(source,args.source_manifest_sha256)))
    except BaseException as exc:failures.append({'stage':'source_after','error':repr(exc)})
    usage=resource.getrusage(resource.RUSAGE_SELF)
    process={'passed':error is None and not failures,'error':error,'finalization_errors':failures,
        'wall_seconds':time.monotonic()-work.start,'max_rss_kib_linux':usage.ru_maxrss,
        'model_loads':0,'foundation_forwards':0}
    write(out/'PROCESS.json',canonical(process))
    print(__import__('json').dumps({'passed':process['passed'],'result':None if result is None else descriptor(stable(out/'RESULT.json',2<<20))},sort_keys=True))
    if not process['passed']:raise SystemExit(1)


if __name__=='__main__':main()
