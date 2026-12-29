"""Finite metadata planner / saved-original admission only. Never launches a job."""
import os
import time
START=time.monotonic()
import argparse
import json
from pathlib import Path
import resource
import sys
import traceback
sys.path.insert(0,str(Path(__file__).resolve().parent/'controls'))
import desktop_io as io
import desktop_contract as dc
import desktop_admission as admission


def main():
    budget=io.Budget(60,30,start=START);os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_AS,(1 << 30,1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU,(80,85))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8 << 20,8 << 20))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    output=None;claimed=False;passed=False;result={'schema':'ndu.desktop-projection.control-result.v1','passed':False}
    try:
        p=argparse.ArgumentParser();p.add_argument('--action',choices=('unit','admit'),required=True)
        p.add_argument('--source-sha256',required=True);p.add_argument('--input',required=True)
        p.add_argument('--input-sha256',required=True);p.add_argument('--output',required=True)
        a=p.parse_args()
        before=io.source(dc.SOURCE,a.source_sha256,budget.work_check)
        raw=io.read(a.input,1 << 20,check=budget.work_check)
        io.need(io.pin(raw)['sha256']==a.input_sha256,'Exact original root metadata input')
        value=io.parse(raw);output=io.path(a.output)
        io.need(output.parent==dc.REMOTE and output.name.startswith('control_')
                and len(output.name)<=100,'Independent create-only metadata output namespace')
        io.mkdir(output);claimed=True
        io.write(output/'INPUT.original.json',raw,1 << 20,budget.work_check)
        generated=[]
        if a.action=='unit':
            io.need(type(value) is dict and set(value)=={'schema','execution_authorized','stage','unit_id','column',
                    'preparation','input','forward_actual','placement'}
                    and value['schema']=='ndu.desktop-projection.unit-intent.v1'
                    and value['stage']=='forward' and value['unit_id'] in ('02','03'),
                    'Root actual unit input, with no synthetic forward or cotangent')
            base=dc.REMOTE/('unit_'+value['unit_id'])
            if not base.exists():io.mkdir(base)
            unit=dc.work_root(value['stage'],value['unit_id'],value['column'])
            if not unit.exists():io.mkdir(unit)
            io.path(unit,True)
            cfg={**value,'schema':'ndu.desktop-projection.unit-binding.v1',
                 'source_manifest_sha256':a.source_sha256,
                 'normal_request_path':str(unit/(value['stage']+'.NORMAL_REQUEST.json'))}
            dc.unit_config(io.canonical(cfg))
            destination=unit/(value['stage']+'.BINDING.json');kind=value['stage'];unit_id=value['unit_id'];column=value['column']
        else:
            io.need(type(value) is dict and set(value)=={'schema','stage','unit_id','column','actual'}
                    and value['schema']=='ndu.desktop-projection.admit-intent.v1'
                    and value['stage']=='forward' and value['column'] is None,
                    'Only complete actual saved unit evidence')
            result['admission']=admission.completed_unit(value['actual'],a.source_sha256,
                                    value['stage'],value['unit_id'],budget.work_check,column=value['column'])
        if a.action!='admit':
            br=io.canonical(cfg)
            generated.append(io.write(destination,br,1 << 20,budget.work_check))
            rq=dc.normal_request(kind,str(destination),io.pin(br)['sha256'],unit_id,column)
            generated.append(io.write(cfg['normal_request_path'],io.canonical(rq),1 << 20,budget.work_check))
            result['normal_request']=rq
        result['generated']=generated
        after=io.source(dc.SOURCE,a.source_sha256,budget.work_check)
        io.need(before==after,'Complete control source postimage')
        result.update(passed=True,action=a.action,source_manifest_sha256=a.source_sha256,
                      source_before=before,source_after=after,service_calls=0,scientific_calls=0,
                      elapsed_seconds=time.monotonic()-START)
        passed=True
    except BaseException as e:
        passed=False;result['passed']=False
        budget.close();result['error']={'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc()}
    budget.close();passed=passed and result.get('passed') is True and not result.get('error') and not budget.expired
    result['passed']=passed
    if claimed:
        row=io.write(output/'RESULT.json',io.canonical(result),8 << 20,budget.check)
        print(json.dumps({'passed':passed,'result':row,'service_calls':0,'scientific_calls':0},sort_keys=True),flush=True)
    else:
        print(json.dumps(result,sort_keys=True),flush=True)
    budget.check();os._exit(0 if passed else 1)


if __name__=='__main__':
    main()
