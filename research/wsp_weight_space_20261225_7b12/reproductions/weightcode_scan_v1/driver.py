from __future__ import annotations
import dataclasses, datetime, hashlib, json, os, resource, sys, time, traceback
from pathlib import Path

SOURCE=Path('/tmp/wsp25_weightcode_source_7b12')
OUT=Path('/tmp/wsp25_weightcode_scan_run_7b12')
sys.path.insert(0,str(SOURCE/'upstream'))
import numpy as np
from weightcode.baselines.instance_io import load_instance
from weightcode.common.identity import params_sha256,save_params
from weightcode.examples.scan import test_rows,PROGRAM_SHA256,CHILD_SHA256,TEST_SHA256
from weightcode.examples.replay import replay_session,recorded_experience_sha256
from weightcode.harness.seqskill import scan_experience
from weightcode.sandbox.program import UnisolatedRunner
from weightcode.evalkit.scanskill import scan_readout_arrays,predict

def durable(name,obj):
    with (OUT/name).open('x') as f:
        json.dump(obj,f,indent=2,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())

def event(kind,**kw):
    r={'kind':kind,'utc':datetime.datetime.now(datetime.UTC).isoformat(),**kw}
    with (OUT/'EVENTS.jsonl').open('a') as f:
        f.write(json.dumps(r,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())
    print(json.dumps(r),flush=True)

def usage():
    a=resource.getrusage(resource.RUSAGE_SELF);b=resource.getrusage(resource.RUSAGE_CHILDREN)
    return {'self_cpu':a.ru_utime+a.ru_stime,'child_cpu':b.ru_utime+b.ru_stime,
            'self_peak_rss_kib':a.ru_maxrss,'child_peak_rss_kib':b.ru_maxrss,'wall':time.monotonic()}

calls=[];began=usage()
try:
    original=load_instance(SOURCE/'hf/weights/instances/ncc5c260f')
    def forward(params,x):
        s=usage();y=original.forward(params,x);e=usage()
        record={'call':len(calls)+1,'rows':len(x),'self_cpu':e['self_cpu']-s['self_cpu'],
                'wall':e['wall']-s['wall'],'params_sha256':params_sha256(params)}
        calls.append(record);event('parent_process_forward_completed',**record)
        return y
    instance=dataclasses.replace(original,forward=forward)
    new,old=test_rows(SOURCE/'scan',instance.private)
    experience=scan_experience(instance)
    session=SOURCE/'hf/records/sessions/s9be29c2c302e4daa'
    assert experience[1]['content_sha256']==recorded_experience_sha256(session)
    event('identity_and_experience_qualified',base_sha256=instance.params_sha256,test_sha256=TEST_SHA256)
    before=usage();event('single_program_dispatch_intent',program_sha256=PROGRAM_SHA256)
    replay=replay_session(instance,session,PROGRAM_SHA256,CHILD_SHA256,
                          UnisolatedRunner(Path(sys.executable),2*1024**3,1),OUT/'replay',experience=experience)
    after=usage();durable('REPLAY.json',replay.record)
    event('single_program_completed',exact=replay.exact,changed=replay.n_changed,
          child_cpu=after['child_cpu']-before['child_cpu'],wall=after['wall']-before['wall'])
    variants={'full':replay.child,
              'embedding_only':{k:(replay.child[k] if k=='tok_emb.weight' else v) for k,v in instance.params.items()},
              'head_only':{k:(replay.child[k] if k in ('head.weight','head.bias') else v) for k,v in instance.params.items()}}
    arms={}
    for name,p in variants.items():
        changed={k:int(np.count_nonzero(v!=instance.params[k])) for k,v in p.items() if not np.array_equal(v,instance.params[k])}
        digest=save_params(OUT/(name+'.npz'),p)
        arms[name]={'params_sha256':digest,'changed_by_tensor':changed,'changed_total':sum(changed.values())}
    durable('FROZEN_ARMS_BEFORE_TEST.json',arms)
    # One parent prediction per group, shared by the original readout API.
    base_pred={k:predict(forward,instance.params,rows['x'],1024) for k,rows in [('new',new),('old',old)]}
    np.savez(OUT/'parent_predictions.npz',**base_pred)
    results={}
    for name,p in variants.items():
        before=usage();event('fixed_arm_readout_intent',arm=name)
        r=scan_readout_arrays(new,old,forward,instance.params,p,1024,base_pred=base_pred)
        after=usage();r.update(arms[name]);r['self_cpu']=after['self_cpu']-before['self_cpu'];r['wall']=after['wall']-before['wall']
        durable(name+'_RESULT.json',r);results[name]=r
        event('fixed_arm_readout_complete',arm=name,new=r['new'],old=r['old'])
    assert params_sha256(instance.params)==original.params_sha256
    ended=usage()
    summary={'completed':True,'replay':replay.record,'variants':results,'source_commit':'1f44b6601aeb2d0ec9925ca657f2b51bed5e1c0b',
             'test_sha256':TEST_SHA256,'parent_forward_calls':len(calls),'parent_forward_rows':sum(c['rows'] for c in calls),
             'program_dispatches':1,'program_forward_calls_instrumented':False,'gradient_updates':0,'LLM_calls':0,
             'usage_before':began,'usage_after':ended,'parent_unchanged':True,'python':sys.version,'numpy':np.__version__,
             'published_counts_match':results['full']['new']['em_child']==2563/2568 and results['full']['old']['em_child']==.996}
    durable('RESULT.json',summary);event('completed',record='RESULT.json')
except BaseException as e:
    durable('FAILURE.json',{'error_type':type(e).__name__,'error':str(e),'traceback':traceback.format_exc(),
                            'completed_forward_calls':calls,'usage':usage(),'initial_usage':began})
    event('failed',error_type=type(e).__name__);raise
