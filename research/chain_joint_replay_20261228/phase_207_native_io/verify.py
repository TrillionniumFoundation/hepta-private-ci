"""Offline replay of the ROG #202 transfer. Does not execute any archived command."""
import ast
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import zlib

ROOT=Path(__file__).resolve().parent
LOCK='86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
REF='1ce7a71f52cb8c0de194a5fa8e92a5875d2df254'
BASE='bfe65a15dbffd956c818c689b3d6ba99cdd0276f'
FIRST='b83ec8ca57a014eaebce216e3daa77e5127c1b09'
SECOND='ffe95bf4e508198cd291f5899e2253c095aed3b2'
SEALS={'181':'713ff0bc4e09c655a50cecaee2001ed2e755bef2ed2dc0a5e22a568b6c58f2d8','202':'9a1484883d8dd87fc10f4903f34d528d9bb00d54fe866c8e8767c049a5ccfa24','202follow':'54f51d0f2e013b01deeef208672b083cfff794398b1484d1bdd7ec134f58a275'}
def need(condition,context):
    if not condition:raise ValueError(context)
def read(name):return (ROOT/name).read_bytes()
def sha(b):return hashlib.sha256(b).hexdigest()
def plain(s):return zlib.decompress(base64.b64decode(s,validate=True))
def one(pattern,s):
    [item]=re.findall(pattern,s,re.M)
    return item
def worker(name):
    d=json.loads(read(name+'.receipt.json'))
    need(d['job_id']==read(name+'.job').decode().strip(),'job')
    need(d['host']==('ai395' if name=='volume' else 'rog'),'host')
    expected=('failed',1) if name in ('run','precheck') else ('succeeded',0)
    need((d['state'],d['exit'])==expected,'wrapper state')
    return d['output']
def prior():
    manifests={}
    for key,h in SEALS.items():
        b=read('manifest'+key)
        need(sha(b)==h,'prior manifest')
        manifests[key]={name:digest for digest,name in [ln.split('  ')for ln in b.decode().splitlines()]}
    for key in ('202','202follow'):
        need(sha(read('previous'+key+'.json'))==manifests[key]['result.json'],'prior summary')
    a=json.loads(read('previous202.json'))
    b=json.loads(read('previous202follow.json'))
    need(a['base_tree']==BASE and a['candidate_tree']==b['original_tree']==FIRST and b['supplement_tree']==SECOND,'pinned trees')
    need(a['lock_sha256']==LOCK,'lock')
    for key,name in [('202','tests.rs'),('202follow','sequence_tests.rs'),('202','candidate.patch'),('202follow','query.patch')]:
        need(sha(read(name))==manifests[key][name],'prior source or patch')
    patches={}
    scripts=read('run.py').decode()
    for label,z,h in re.findall(r"^apply\('([^']+)','([^']+)','([^']+)'",scripts,re.M):
        name,key={'181':('experiment.patch','181'),'202':('candidate.patch','202'),'supplement':('query.patch','202follow')}[label]
        need(sha(plain(z))==h==manifests[key][name],'patch identity')
        patches[label]=h
    need(len(patches)==3,'input count')
    return a,b,patches
def exact_order(a,b):
    result=[]
    for row in a['attempts']:
        name=row['selector']
        args=[name,'--exact','--nocapture','--test-threads=1']+(['--ignored']if name.endswith('consumer_process_restart')else [])
        result.append(('first-'+str(row['index']),args,False,row['exit'],row['elapsed_ns']))
    for row in a['directory_rechecks']:
        result.append(('review-'+str(row['index']),row['argv'],True,row['exit'],row['elapsed_ns']))
    row=b['original_sequence']
    result.append(('sequence',row['argv'],False,row['exit'],row['duration_ns']))
    for j,row in enumerate(b['supplement_attempts']):result.append(('second-'+str(j),row['argv'],False,row['rc'],row['elapsed_ns']))
    for j,row in zip([1,0],b['reverse']['attempts']):result.append(('reverse-'+str(j),row['argv'],False,row['exit'],row['elapsed_ns']))
    need(len(result)==22,'matched selectors')
    return result
def storage(s):
    ai=one(r'^previous-202 ext4 259:2 259 2 (\w{64})$',worker('volume'))
    first=worker('precheck')
    index=worker('index')
    need('ambiguous argument' in first and "'HEAD'" in first,'initial missing HEAD')
    rog=one(r"^disk \('ext4 259:2', \(259, 2\), '(\w{64})', \d+\)$",index)
    require_index=one(r'^index (\w{64})$',index)
    need(rog!=ai and rog in first and LOCK in index,'filesystem comparison')
    for script in ('run.py','continue.py'):
        need("initial_index='"+require_index+"'" in read(script).decode(),'index binding')
    rows=re.findall(r'^placement (\S+) (\S+) ext4 259:2 (\d+) (\d+)$',s,re.M)
    low=min(int(lo) for _,_,_,lo in rows)
    need(all(h==rog and int(free)>=int(lo)>43*1024**3 for _,h,free,lo in rows),'volume or reserve')
    need(rows[0][0]=='start' and rows[-1][0]=='finish','placement boundaries')
    need(s.count('priority 18 idle 1')==2,'low priority')
    checks=[int(one(r"^disk .*?, (\d+)\)$",out))for out in (first,index)]
    need(min(checks)>43*1024**3,'preflight storage reserve')
    return dict(minimum_preflight_bytes=min(checks),first_volume=ai,rog_volume=rog,filesystem='ext4',minimum_sampled_free_bytes=low,placements=len(rows)),[label for label,_,_,_ in rows]
def stages(s,a,b,patches):
    need('unable to read aa06359f95f52b568af7014fdbbcfda2ab273302' in worker('run'),'missing comparison object')
    need('tool rustc rustc 1.95.0 'in s and 'tool cargo cargo 1.95.0 'in s,'toolchain')
    need('cache 162 '+LOCK in s,'offline cache')
    for stage,h in patches.items():need(f'applied {stage} {h}'in s,'applied bytes')
    need(s.count('baseline-blob ')==3,'restored comparison blobs')
    trees=re.findall(r'^tree (\w+) (\d+) (\d+)$',s,re.M)
    need({t for t,_,_ in trees}=={REF,BASE,FIRST,SECOND},'tree IDs')
    for t,n,m in trees:need(int(n)==(5694 if t in [REF,BASE]else 5695) and int(m)==36222,'sparse source count')
    commands=[]
    for label,rc,n,digest,raw in re.findall(r'^command (\S+) (\d+) (\d+) (\w+) (\[.*\])$',s,re.M):
        argv=json.loads(raw)
        need(rc=='0','command result')
        if label.endswith('-dev'):need(argv[-1]=='--dev','dev')
        if label.endswith('-fmt'):need(argv[-1]=='--check','format')
        if label.endswith('-staged'):need(argv[-1]=='--staged','staged')
        if label.endswith(('-build','-lint')):need('--locked'in argv and '--offline'in argv,'offline')
        if label.endswith('-build'):need(argv[-2:]==['--lib','--no-run'],'unit build')
        if label.endswith('-lint'):need(argv[-5:]==['--lib','--tests','--','-D','warnings'],'strict lint')
        commands.append(label)
    expect=['restore-dev']+[kind+'-'+task for kind in ['first','second']for task in ['dev','fmt','staged','build','lint']]
    need(commands==expect,'build sequence')
    images={}
    for kind,exe,roster,n in re.findall(r'^image (\S+) (\w+) (\w+) (\d+)$',s,re.M):
        expected=(a['roster_sha256'],1003) if kind=='first'else (b['supplement_roster'],1004)
        need((roster,int(n))==expected,'roster')
        images[kind]=dict(exe=exe,roster=roster,size=int(n))
    need(set(images)=={'first','second'},'image set')
    return images
def decode_trials(s,images,placements):
    a,b,_=prior()
    specs=exact_order(a,b)
    rows=re.findall(r'^native (\S+) (\d+) (\d+) (\w{64}) (\S+)$',s,re.M)
    need(len(rows)==len(specs),'native count')
    want_placements=['start','resumed','first-compile']
    trials=[]
    concat=bytearray()
    for (label,code,ns,seal,z),(key,args,trace,old_exit,old_ns)in zip(rows,specs):
        need(label==key,'order')
        if key=='review-5':want_placements.append('first-lint-end')
        if key=='second-0':want_placements.append('second-compile')
        if key=='reverse-1':want_placements.append('second-lint-end')
        want_placements.extend([key+'-before',key+'-after'])
        packed=plain(z)
        need(sha(packed)==seal,'trial digest')
        concat.extend(packed+b'\n')
        row=json.loads(packed)
        profile='second' if label.startswith(('second-','reverse-'))else 'first'
        need(row['label']==key and row['backtrace']==trace and row['argv']==args,'exact arguments')
        need(row['binary']==images[profile]['exe'],'binary')
        need(row['rc']==int(code)in (101,0)and 0<row['elapsed_ns']==int(ns),'native exit')
        log=row['log']
        need(sha(log.encode())==row['log_sha256'],'log hash')
        need(row['raw_sha256']==row['log_sha256']or'<HOME>/'in log,'masking')
        need('running 1 test'in log and 'test '+args[0]+' ...'in log,'exact invocation')
        summary='ok. 1 passed; 0 failed'if code=='0'else 'FAILED. 0 passed; 1 failed'
        need(f'test result: {summary}; 0 ignored; 0 measured; {images[profile]["size"]-1} filtered out;'in log,'libtest')
        trials.append(dict(label=label,selector=args[0],profile=profile,backtrace=trace,ai_exit=old_exit,ai_ns=old_ns,rog_exit=int(code),rog_ns=int(ns),sha256=row['log_sha256'],log=log))
    need(placements==want_placements+['finish'],'before and after each call')
    code,minimum,key,raw=one(r'^terminal (\d+) (\d+) (\w+) (\{.*\})$',s)
    need(int(code)==max(x['rog_exit']for x in trials)and json.loads(raw)=={x['label']:x['rog_exit']for x in trials},'wrapper test exit')
    need(int(minimum)>43*1024**3 and key==sha(concat),'sealed attempts')
    return trials

def probes(log):
    groups={}
    for line in log.splitlines():
        if 'cell_rendezvous_timing_event 'not in line:continue
        event=dict(re.findall(r'(\w+)=(\S+)',line))
        events=groups.setdefault(event['role'],[])
        need(int(event['sequence'])==len(events),'event sequence')
        need(not events or int(events[-1]['at_ns'])<=int(event['at_ns']),'time order')
        events.append(event)
    commits=[]
    for role,events in groups.items():
        used=one(r'cell_rendezvous_timing_buffer role='+role+r' .+? used=(\d+) overflow=0 ',log)
        need(int(used)==len(events),'probe count')
        clock=None
        for i,e in enumerate(events):
            stage=e['stage']
            if stage=='directory_clock_cas'and e['outcome']=='ok':clock='cas'
            if stage=='directory_reuse_floor':clock='reuse'
            if stage!='directory_write_commit'or e['outcome']=='begin':continue
            start=events[i-1]
            need(start['stage']==stage and start['outcome']=='begin'and e['deadline_ns']==start['deadline_ns']and clock in ('cas','reuse'),'matching commit')
            next_start=next((j for j in range(i+1,len(events)) if events[j]['stage']=='directory_owner_lock'and events[j]['outcome']=='begin'),len(events))
            reads=[x for x in events[i+1:next_start] if x['stage']=='directory_readback_commit'and x['outcome']=='ok']
            need(len(reads)<=1,'readback count')
            commits.append(dict(role=role,sequence=start['sequence'],begin_ns=int(start['at_ns']),clock=clock,kind=start['kind'],duration_ns=int(e['at_ns'])-int(start['at_ns']),result=e['outcome'],expired=e['expired'],confirmed=bool(reads)))
            clock=None
    return sorted(commits,key=lambda c:c['begin_ns']),groups

def evaluate(output=None):
    a,b,patches=prior()
    s=worker('run')+'\n'+(worker('continue')if output is None else output)
    disk,placements=storage(s)
    images=stages(s,a,b,patches)
    trials=decode_trials(s,images,placements)
    events=[]
    all_commits=[]
    exchanges=[]
    for row in trials:
        log=row.pop('log')
        label=row['label']
        for order,(attempt,kind,phase,ns,size,err)in enumerate(re.findall(r'cell_discovery phase=exchange ordinal=(\d+) kind=(\d+) last_stage=(\S+) elapsed_ns=(\d+) received_bytes=(\d+) failure=([^\n]+)',log)):
            exchanges.append(dict(label=label,position=order,ordinal=int(attempt),kind=int(kind),last_stage=phase,elapsed_ns=int(ns),received_bytes=int(size),outcome=err))
        if label=='sequence':
            row['setup_ns']=int(one(r'phase=setup_complete elapsed_ns=(\d+)',log))
            need(row['setup_ns']<10**10 and log.count('phase=accept_loop_ready')==2,'dual bootstrap setup')
        if label not in ('second-0','reverse-0'):continue
        commits,groups=probes(log)
        events.extend(dict(label=label,**e)for group in groups.values()for e in group)
        all_commits.extend(dict(label=label,**c)for c in commits)
        if row['rog_exit']==0:
            n=int(one(r'cell_client_read confirmed_revision=(\d+)',log))
            need(n==sum(c['role']=='caller'and c['clock']=='cas'for c in commits)-1,'confirmed revision minus prefill')
            row['confirmed_revision']=n
    result=dict(trees=[FIRST,SECOND],patches=patches,disk=disk,images=images,trials=trials)
    return result,exchanges,all_commits,events
def check_facts(summary,exchanges,commits,events):
    need(len(events)==240 and len(commits)==12,'probe counts')
    need(len(exchanges)==19 and all(e['last_stage']=='complete'and e['outcome']=='None' for e in exchanges),'exchange tally')
    for kind,number in ((2,7),(1,12)):
        rows=[e for e in exchanges if e['kind']==kind]
        need(len(rows)==number and all(e['elapsed_ns']<200_000_000 for e in rows),'wire limits')
        need(all(e['received_bytes']in ([41]if kind==2 else [345,680])for e in rows),'reply bytes')
    for name in ['second-0','reverse-0']:
        local=[c for c in commits if c['label']==name]
        need([c['role']for c in local]==['caller','caller','server','caller','caller','caller'],'role sequence')
        need([c['clock']for c in local]==['cas','cas','reuse','reuse','cas','reuse'],'clock sequence')
        need(all(c['confirmed']and c['result']=='ok'and c['expired']=='false'for c in local),'successful readback')
        need(any(r['label']==name and r.get('confirmed_revision')==2 for r in summary['trials']),'durable revision')
    need([r['rog_exit']for r in summary['trials']]==[0]*22,'observed native state')
    need([r['selector']for r in summary['trials'][18:20]]==[r['selector']for r in reversed(summary['trials'][20:])],'supplement order')
    need(len({r['selector']for r in summary['trials']})==16,'distinct test names')
def csv_rows(rows):
    text=io.StringIO()
    writer=csv.DictWriter(text,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode()
def render():
    s,x,c,e=evaluate()
    check_facts(s,x,c,e)
    return {'result.json':(json.dumps(s,indent=2)+'\n').encode(),'exchanges.csv':csv_rows(x),'commits.csv':csv_rows(c),
            'events.jsonl':(''.join(json.dumps(row,sort_keys=True)+'\n'for row in e)).encode()}
def members():
    expected=set()
    for line in read('SHA256SUMS').decode().splitlines():
        digest,name=line.split('  ')
        need(re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.-]*',name) and name not in expected,'member path')
        need((ROOT/name).is_file()and not (ROOT/name).is_symlink()and sha(read(name))==digest,'member digest')
        expected.add(name)
    need(expected=={p.name for p in ROOT.iterdir()if p.name not in ('SHA256SUMS','__pycache__')},'exact files')
if __name__=='__main__':
    members()
    for name,data in render().items():need(data==read(name),'derived '+name)
    print('verified',FIRST,SECOND,'14 / 3 / 1 / 2 / 2 matched runs, 19 exchanges, 12 traced commits')
