"""Bind one additional run to the original 1B model, independent HIA calls and both Rust owners."""
import argparse
import json
from pathlib import Path
import sys
import struct
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from same_job import OUT,BASE,job,need,online,original,package,sha
from same_probe import example,streams,summarize
import large_check as large
from check_cold import digest,owner,parent,read,receipt_for

INDEX='4881937360fe8e5ee6cc4280f6135384dace4cec5bd21684f3f1b03296466dcf'
SCRIPT='4ae9b8c5b2e3b6af2513311d49bfa064aa786906123119f46dc70fe09dc6fd93'


def identity(repo):
    tree=read(OUT/'ONE_TREE.json')
    meta=read(OUT/'JOBS.json')['ONE']
    previous=read(original.OUT/'ONE_TREE.json')
    known=read(original.OUT/'JOBS.json')['ONE']
    need(meta['tree']==tree['index_sha256']==INDEX and previous['index_sha256']==BASE==tree['parent_freshwide']
         and set(tree['files'])==set(previous['files'])
         and {k for k,v in tree['files'].items() if previous['files'][k]!=v}=={job.LIVE},'driver only')
    need(meta['script']==SCRIPT and set(meta)==set(known)
         and {k for k in known if meta[k]!=known[k]}=={'bytes','script','tree'},'same model and services')
    identity=large.sources(repo)
    need(meta['identity']==sha(job.canonical(identity)) and meta['driver']==identity['files']['service.py'],
         'HIA service')
    for name,path in [('issue.py',original.fresh.HERE/'issue.py'),
                      ('provider.py',repo/'tools/hcsn/int01_handoff_20261229/provider.py')]:
        text=path.read_text()
        if name=='issue.py':
            text=original.once(text,'(scale,part,step)==(0,1,3)','(part,step)==(1,3)')
        need(meta['issue'][name]==sha(text.encode()),'provider')
    return tree,meta


def interval(pairs):
    # Positive targets here allow a direct Euclidean interval calculation.
    src=pairs['original'][0]
    other=pairs['alternate'][0]
    state=lambda b:int.from_bytes(b[200:216],'big',signed=True)
    x,y=map(state,(src,other))
    d,t,e=struct.unpack('>qQQ',src[216:240])
    m=t+e
    numerator=lambda v:t*v+d*e*(1<<37)
    q,r=divmod(numerator(x),m)
    q2,r2=divmod(numerator(y),m)
    need(x==y+1 and (x^y)==1 and r-r2==t and q==q2 and d>0 and y>0,'paired remainders')
    lower=-((d*e*(1<<37)-q*m)//t)
    upper=((q+1)*m-1-d*e*(1<<37))//t
    need((lower,upper)==(y,x) and numerator(lower-1)//m==q-1 and numerator(upper+1)//m==q+1,
         'exact preimage')
    for key in pairs:
        out=pairs[key][1][-192:]
        need(q==int.from_bytes(out[120:136],'big',signed=True) and
             q>>37==int.from_bytes(out[136:144],'big',signed=True),'observed state')
    return dict(tau=t,elapsed=e,drive=d,denominator=m,remainder=r,alternate_remainder=r2,
                minimum=lower,maximum=upper,state=q)


def reject(obs,proof):
    need([r['alternate'] for r in obs['vm']]==[None,None,None,proof['alternate']['file']],'parent file')
    writer=obs['cold'][1]['evidence']
    main=obs['vm'][3]
    need(writer['alternate']==proof['alternate'] and writer['tag']=='request' and
         writer['wire']==main['wire']==proof['original']['wire'],'writer and supervisor')
    need(main['denials']==dict(length=2,projection=1,state=1,request=4) and
         main['recoveries']==8 and main['rechecked']==24 and main['before']==writer['anchor'] and
         main['before']!=main['after'],'request rejection and recoveries')
    need(obs['cold'][0]['evidence']['alternate'] is None and obs['cold'][0]['evidence']['tag']=='exit',
         'separate exit')
    return dict(file=writer['alternate']['file'],pending=main['before'],after=main['after'],
                accepted_checkpoint=main['checkpoint'],writer_denial=writer['tag'],
                supervisor_request_rejections=main['denials']['request'],identical_reply_denials=2,
                receipt_of_persisted_model_row=writer['record'])


def restored(obs,plan,ref):
    last=ref[5]
    row={k:last[k] for k in ('scores_q24','prediction_q24','before','after')}
    row.update(index=3,input_q24=plan['inputs'][5])
    row.update({k:obs[k][5] for k in ('latency_micros','observed_memory_bytes','process_peak_bytes')})
    seen=set()
    for i,(child,vm) in enumerate(zip(obs['cold'],obs['vm'][2:],strict=True),1):
        saved=child['saved']
        ev=child['evidence']
        expected=['missing','partial','altered','input']+(['different_scope'] if i==2 else [])
        need((child['part'],child['step'],child['code'],child['rechecked'])==(i,3,73,i+1)
             and child['reads']==len(expected) and child['failures']==expected,'file recovery')
        need(ev['wire']==vm['wire'] and digest(ev['anchor'])==vm['before'] and
             digest(child['before'])!=vm['before'],'owner transition')
        if i==2:
            need(child['before']==obs['vm'][2]['after'],'prior partition')
        need(set(saved)=={'request','row','receipt'} and saved['row']==row and
             sha(job.canonical(saved))==ev['record'],'model readback')
        need(receipt_for(saved['request'],plan,row,ref[3]['before'])==saved['receipt'],'V1 receipt')
        seen.update((digest(saved['request']),digest(saved['receipt'])))
    need(len(seen)==4,'scopes')
    return sha(job.canonical(row))


def verify(repo,old=None,later=None,assets=None,library=None,compiler=None):
    tree,meta=identity(repo)
    if any(v is not None for v in (old,later,assets,library,compiler)):
        need(all((old,later,assets,library,compiler)),'all dependencies')
        got,material,script=package(repo,old,later,assets,library,compiler)
        need(got==tree and material==meta and sha(script)==SCRIPT,'generated job')
    with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',{'ONE':INDEX}):
        obs,plan,result=parent.observed(repo,'ONE')
    with patch.object(parent,'OUT',original.OUT),patch.object(parent,'LABEL_INDEX',large.INDEX):
        baseline,prior,_=parent.observed(repo,'ONE')
    need(plan==prior and set(obs)==set(baseline) and obs['event_root']==baseline['event_root'],'same inputs')
    ref=parent.reference('ONE',plan,obs)
    rows,updates=parent.decode(obs,ref,3)
    previous,original_updates=parent.decode(baseline,ref,3)
    need(updates==original_updates and rows[:6]==previous[:6],'unchanged physical and temporal decisions')
    fields=['config','normalization','drive_q24','trace_q61','projection_q24','prior_q61']
    need(all(a[k]==b[k] for a,b in zip(rows,previous,strict=True) for k in fields),'all observed states')
    abi=list(parent.abi_rows('1B',updates,steps=3))
    data=b''.join(job.canonical(r)+b'\n' for r in abi)
    digest_abi=sha(data)
    known=read(original.OUT/'RESULT.json')['runs']['ONE']
    need(digest_abi==known['abi'] and len(abi)==64,'independent original output')
    batches=owner.batch(abi)
    large.frames(repo,'ONE',batches,obs,3)
    source=restored(obs,plan,ref)
    pairs=streams(repo)
    proofs=summarize(pairs)
    need(proofs==read(OUT/'PREFLIGHT.json'),'provider pair')
    request,answer=pairs['original'][0],pairs['original'][1][-192:]
    need(batches[7]==request+answer,'latest Prediction frame')
    details=reject(obs,proofs)
    denials,scans=owner.retries(rows,obs['vm'],True)
    extra=((3,1),(3,2))
    native=owner.transcript(obs['native'],batches,3,True,scans+5,extra)
    need(native==known['native'] and denials==47,'same downstream evidence')
    for field in ('artifact','export','service','library_source','ordered_decisions'):
        need(obs['native'][field]==baseline['native'][field],field)
    live=dict(obs['online'])
    vm=live.pop('measured_vm_ns')
    scalar=live.pop('measured_native_ns')
    base={k:v for k,v in baseline['online'].items() if k not in ('measured_vm_ns','measured_native_ns')}
    need(min(vm,scalar)>0 and live==base and live['identity']==meta['identity']
         and live['vm_calls']==len(abi) and live['decision_transcript']==sha(b''.join(batches)),
         'resident interpreter')
    costs=parent.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes',
                                        'process_peak_bytes')],6,'1B')
    m=example(repo)
    point={k:m[k] for k in ('size','generation','index','partition','lane','offset','old','altered',
                            'new_state','projection')}
    return dict(result,interval=interval(pairs),source_record=source,abi=digest_abi,model=costs,point=point,providers=proofs,
                rejection=details,commits=42,readbacks=42,replays=42,physical_forwards=6,vm_calls=len(abi),
                native=native,vm_steps=live['steps'],measured_vm_ns=vm,measured_native_ns=scalar,
                main_rejections=denials,main_process_failures=15,main_altered_copies=31,
                main_readonly_alternate=1,writer_exits=2,negative_readbacks=9,recovered_from_files=2,
                writer_denials=2,provider_children_main=19,provider_children_exiting_owner=18,
                power_loss=False,production=False,worker_restart=False,training=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library','compiler'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library,a.compiler),indent=2,sort_keys=True))

