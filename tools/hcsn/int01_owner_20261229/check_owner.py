"""Check observed owner retries against forward scans, HIA byte streams and the native transcript."""
import argparse
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from make_job import CASES,KERNEL,OUT,SIZES,core,frames,install,job,need,package,sha
import verify_native as parent
from verify_native import read

INDEX={'SMALL':'78c89caf96569858ec2fdf17933855b322aa4bd0f6e92ee8f179d298c2c6e2aa',
       'HALF':'ffd011883bfd8d1fee517b3c569ed92aa746ea4cc68af8eb47fe7189542f45e9',
       'ONE':'ffd011883bfd8d1fee517b3c569ed92aa746ea4cc68af8eb47fe7189542f45e9'}


def denials(small,step,part):
    counts=dict(request=4,length=2,state=1,projection=1)
    if small and (step,part)==(3,1):
        counts['exit']=15
    return counts


def schedule(n,small,extra=()):
    ordered=bytearray()
    for generation in range(2):
        start=generation*2*(n-1)
        for step in range(2,n+1):
            i=start+2*(step-2)
            for part in [1,2]:
                idx=i+part-1
                if generation==1 and step in (2,3):
                    repeats=sum(denials(small,step,part).values())+extra.count((step,part))
                    ordered.extend(bytes(range(start,idx))*repeats)
                ordered.extend([128+idx,idx])
            ordered.extend(range(start,i+2))
        ordered.extend(range(start,start+2*(n-1)))
    return bytes(ordered)


def batch(abi):
    result=[]
    for i in range(0,len(abi),8):
        group=abi[i:i+8]
        raw=b''.join(bytes.fromhex(r[k]) for k in ['input_hex','output_hex'] for r in group)
        need([r['lane'] for r in group]==list(range(8)) and len(raw)==512,'lane order')
        result.append(raw)
    need(len(set(result))==len(result),'unique batches')
    return result


def stream(raw,size,batches):
    scale=SIZES.index(size)
    n=core.STEPS[size]
    accepted=[]
    failures=[]
    while raw:
        s,part,step,status=raw[:4]
        end=326+int.from_bytes(raw[4:6],'big')
        need(s==scale and part in [1,2] and step in [2,3] and 326<=end<=len(raw),'frame')
        offset=2*(n-1)+2*(step-2)+part-1
        packet=raw[6:end]
        expect=batches[offset]
        if status:
            need((s,part,step)==(0,1,3) and accepted==[(1,2)],'VM failure location')
            need(packet[:320] in [expect[:320],expect[:312]+bytes(8)],'VM failure bytes')
            need(packet[320:]==expect[320:len(packet)],'VM prefix')
            failures.append(len(packet)-320)
        else:
            need(packet==expect,'VM and fresh physical decision disagree')
            accepted.append((part,step))
        raw=raw[end:]
    need(accepted==[(1,2),(1,3),(2,2),(2,3)],'VM decisions')
    need(failures==([0]*13+[81,192] if scale==0 else []),'VM failures')
    return len(failures)


def retries(rows,records,small):
    checkpoints={(r['index'],r['partition']):r['checkpoint'] for r in rows if r['generation']==2}
    stamps=set()
    attempts=reruns=0
    for (step,part),row in zip([(2,1),(2,2),(3,1),(3,2)],records,strict=True):
        expected=denials(small,step,part)
        count=sum(expected.values())
        scans=count*(2*(step-2)+part-1)
        need(row['denials']==expected and row['recoveries']==count and row['rechecked']==scans
             and (row['generation'],row['step'],row['part'])==(2,step,part)
             and row['checkpoint']==checkpoints[step,part],'typed retry')
        for stamp in (row['before'],row['after']):
            need(re.fullmatch('[0-9a-f]{64}',stamp) and stamp!=parent.ZERO and stamp not in stamps,
                 'journal stamp')
            stamps.add(stamp)
        attempts+=count
        reruns+=scans
    return attempts,reruns


def transcript(native,batches,n,small,scans,extra=()):
    need(native['ordered_decisions']==job.index_id([sha(b) for b in batches]),'HIA decisions')
    seen=parent.unwrap(native['schedule'],125000)
    want=schedule(n,small,extra)
    normal=parent.expected_schedule(n)
    need(seen==want and len(seen)==len(normal)+scans,'CJ03 reopen schedule')
    need(bytes(x for x in seen if x>=128)==bytes(range(128,128+len(batches))),'once per decision')
    data=b''.join(batches[x&127] for x in seen)
    need(native['transcript']==sha(data) and native['calls']==8*len(seen),'HIA replay')
    return dict(decision_calls=8*len(batches),parent_calls=8*len(normal),retry_calls=8*scans,
                calls=8*len(seen),transcript=sha(data))


def analyze(repo,label,meta,*,supplement=None):
    size=CASES[label]
    n=core.STEPS[size]
    tree=read(OUT/f'{label}_TREE.json')
    prior=read(parent.OUT/f'{label}_TREE.json')
    need(tree['parent_native']==prior['index_sha256']==parent.LABEL_INDEX[label]
         and set(prior['files'])==set(tree['files'])
         and {k for k,v in prior['files'].items() if v!=tree['files'][k]}=={KERNEL,job.LIVE},'source changes')
    base,original,_=parent.observed(repo,label)
    with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
        obs,plan,result=parent.observed(repo,label)
    extra_fields=set() if supplement is None else set(supplement.keys)
    need(plan==original and set(obs)==set(base)|{'vm'}|extra_fields,'same forward plan')
    for k in ['worker','plan','event_root','normalization','trace_config']:
        need(base[k]==obs[k],k)
    for k in ['service','library_source','export','artifact','ordered_decisions']:
        need(obs['native'][k]==base['native'][k],k)
    reference=parent.reference(label,plan,obs)
    rows,updates=parent.decode(obs,reference,n)
    baseline,old_updates=parent.decode(base,reference,n)
    need(updates==old_updates,'same numerical updates')
    for current,prior in zip(rows,baseline,strict=True):
        excluded={'checkpoint','checkpoint_before'} if current['generation']==2 else set()
        # Each second-generation lineage includes the previous generation's measured-cost journal.
        need(all(current[key]==prior[key] for key in current if key not in excluded),'same trace values')
    abi=list(parent.abi_rows(size,updates,steps=n))
    payload=b''.join(job.canonical(r)+b'\n' for r in abi)
    parent.validate_preflight(label,abi,parent.ablate(rows))
    parent.audit_schedule(base['native'],abi)
    batches=batch(abi)
    raw=frames(repo,size)
    need(meta['messages']==sha(raw) and meta['message_bytes']==len(raw),'VM material')
    exits=stream(raw,size,batches)
    denied,reruns=retries(rows,obs['vm'],label=='SMALL')
    extra=()
    if supplement is not None:
        extra=supplement.validate(obs,plan,reference,n,result)
        reruns+=sum(2*(step-2)+part-1 for step,part in extra)
    native=transcript(obs['native'],batches,n,label=='SMALL',reruns,extra)
    latency=parent.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes',
                                           'process_peak_bytes')],2*n,size)
    result.update(size=size,forwards=2*n,commits=14*n,readbacks=14*n,replays=14*n,
                  vm_decisions=4,vm_lanes=32,vm_exits=exits,altered_frames=denied-exits,
                  owner_recoveries=denied,reopened_batches=reruns,abi=sha(payload),native=native,worker=latency)
    return result,payload


def verify(repo,old=None,later=None,assets=None,library=None):
    manifest=read(OUT/'JOBS.json')
    need(set(manifest)==set(CASES),'jobs')
    results={}
    payload=b''
    for label,size in CASES.items():
        if any(x is not None for x in (old,later,assets,library)):
            need(old and later and (bool(assets)==bool(library)),'roots')
            if assets:
                tree,fact,_=package(repo,old,later,assets,library,size)
                need(fact==manifest[label],'script')
            else:
                tree=install(repo,old,later,size)[2]
            need(tree==read(OUT/f'{label}_TREE.json'),'source')
        results[label],data=analyze(repo,label,manifest[label])
        payload+=data
    need(payload==(parent.OUT/'ABI.jsonl').read_bytes(),'same physical corpus')
    total={k:sum(r[k] for r in results.values()) for k in
        ('forwards','commits','readbacks','replays','vm_decisions','vm_lanes','vm_exits',
         'altered_frames','owner_recoveries','reopened_batches')}
    for k in ('decision_calls','parent_calls','retry_calls','calls'):
        total[k]=sum(r['native'][k] for r in results.values())
    return dict(runs=results,total=total,abi_sha256=sha(payload),owner_reopen=True,
                vm_in_same_process=False,owner_process_loss=False,durable_read_port=False,
                power_loss=False,production=False,trained=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library),indent=2))
