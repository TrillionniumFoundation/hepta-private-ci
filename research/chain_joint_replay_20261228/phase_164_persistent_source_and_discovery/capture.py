"""Re-capture these audit records from a local stage directory without modifying it."""
import ast
import base64
import hashlib
import json
import re
import runpy
import zlib
from pathlib import Path

REL = 'trillionnium/crates/trnm-data-availability/src/cell/'
BATCH = REL+'version_retention/tests/shard_plan_capacity.rs'
DIR = REL+'discovery/directory.rs'


def need(cond, why):
    if not cond:
        raise ValueError(why)


def get(path):
    return json.loads(path.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def one(pat, text):
    hits = re.findall(pat,text,re.M)
    need(len(hits)==1,pat)
    return hits[0]


def source(stage):
    v = runpy.run_path(str(stage/'bind146/verify.py'))
    proof,h,_ = v['envelope']()
    idx = v['replay'](proof['index'],h)['keep144']
    git_tree, oid = v['git_tree'], v['oid']
    fixed = {BATCH: stage/'keep144/correct'/BATCH, DIR:stage/'disc137/directory.rs',
             REL+'discovery/tests.rs':stage/'disc137/tests.rs',
             REL+'discovery/transport.rs':stage/'disc137/transport.rs',
             REL+'store.rs':stage/'four141/groups'/REL/'store.rs',
             REL+'network.rs':stage.parent/'preflight'/REL/'network.rs',
             REL+'version_retention/tests.rs':stage/'capacity120/version_retention/tests.rs',
             REL+'cache_wal.rs':stage/'capacity120/cache_wal.rs',
             REL+'cache_budget.rs':stage/'capacity120/cache_budget.rs'}
    raw = {}
    for p,f in fixed.items():
        r=f.read_bytes()
        need(idx[p]==['100644',oid('blob',r),1], 'original '+p)
        raw[p]=r.decode()
    parents={''}
    for p in fixed:
        parts=p.split('/')
        parents.update('/'.join(parts[:n])for n in range(1,len(parts)))
    short, groups={},{}
    for path,t in idx.items():
        if path.rpartition('/')[0] in parents:
            short[path]=t
            continue
        bits=path.split('/')
        i=next(i for i in range(1,len(bits))if '/'.join(bits[:i]) not in parents)
        groups.setdefault('/'.join(bits[:i]),{})['/'.join(bits[i:])]=t
    for p,sub in groups.items():
        short[p]=['40000',git_tree(sub),sum(r[2]for r in sub.values())]
    need(git_tree(short)==v['TIP'][1], 'previous tree')
    head=list(v['TIP'])
    steps=[]
    for tag in ['select154','batch157']:
        cfg=get(stage/(tag+'-config.json'))
        pub=get(stage/(tag+'-published.json'))
        review=get(stage/(tag+'-review.json'))
        need(pub['after']==pub['dest'] and [pub['parent'],pub['ancestor']]==head, 'release chain')
        need(pub['idx']==0 and pub['tree']==cfg['root'] and cfg['parent']==pub['parent'],'publication')
        need(review['exit']==0 and review['state']=='succeeded' and 'verified '+pub['dest']+' '+pub['tree'] in review['output'],'review')
        gates=[json.loads(line)['mode']for line in review['output'].splitlines()if line.startswith('{"result": "PASS"')]
        need(gates==['--dev','--push'],'gates')
        (p,f),=cfg['files']
        (q,blob),=pub['files']
        content=(stage.parent/f).read_bytes()
        need(p==q and blob==oid('blob',content) and p+' '+blob in review['output'], 'raw blob')
        step=dict(parent=head,commit=pub['dest'],tree=pub['tree'],path=p,before=idx[p][1],after=blob,
                  sha256=sha(content),review_sha256=sha(review['output'].encode()),gates=gates,
                  publication=pub,review_output=review['output'])
        idx[p]=['100644',blob,1]
        need(git_tree(idx)==pub['tree'],'full tree')
        head=[pub['dest'],pub['tree']]
        raw[tag]=content.decode()
        steps.append(step)
    return dict(index=short,raw=raw), dict(base=list(v['TIP']),steps=steps,production_activation=False)


def run_capture(stage,tag,runner,label,suffix,n):
    jobs=list((stage/'logs').glob(tag+'-*.json'))
    need(len(jobs)==1,tag)
    status=get(jobs[0])
    t=status['output']
    launch=(stage/runner).read_bytes()
    worker=(stage/'runs'/(tag+'.py')).read_bytes()
    need(worker.endswith(launch),'launched script')
    need(status['job_id']==(stage/'runs'/(tag+'.job')).read_text().strip(),'receipt matching')
    args=ast.literal_eval(one('^args=(.*)$',launch.decode()))
    need("lib=['cargo','test',*args,'--lib']" in launch.decode() and "lib+['--no-run']" in launch.decode(), 'test compile')
    need("['cargo','clippy',*args,'--lib','--tests','--','-D','warnings']" in launch.decode(), 'lint')
    need("['--ignored']if case.endswith('consumer_process_restart')" in launch.decode(), 'explicit restart')
    trees=re.findall(r'^tree (\w+) 5694 36222$',t,re.M)
    binary,obj,roster,size=one(r'^ready '+label+r' (\S+) (\w+) (\w+) (\d+)$', t)
    terminal,tree=one(r'^terminal (\d+) (\w+)', t)
    codes=json.loads(one('^codes (.+)$',t))
    steps={}
    for key in [label+'-dev',label+'-dev-2',label+'-rustfmt',label+'-format','staged-'+label,'build-'+label,label+'-lint']:
        item=re.findall(r'^'+key+r' (\d+) (\d+) (\w+) ',t,re.M)
        if item:
            (rc,length,digest),=item
            steps[key]=[int(rc),int(length),digest]
    need('build-'+label in steps and 'staged-'+label in steps,'build receipt')
    rows=re.findall(r'^run '+label+'-'+suffix+r'-(\d+) (\d+) (\w+) ',t,re.M)
    need([int(i) for i,_,_ in rows]==list(range(n)) and [int(x)for _,x,_ in rows]==codes,'outer codes')
    receipt=dict(outer_exit=status['exit'], state=status['state'], terminal=int(terminal),tree=tree,
        checkpoints=trees, materialized=5694,index_only=36222, sha256=obj,binary=binary, roster_sha256=roster,
        roster_size=int(size),codes=codes, launcher_sha256=sha(launch),worker_sha256=sha(worker),outer_output_sha256=sha(t.encode()),
        build=['cargo','test',*args,'--lib','--no-run'],lint=['cargo','clippy',*args,'--lib','--tests','--','-D','warnings'],
        steps=steps, output_sha256=[x[2]for x in rows])
    if suffix=='test':
        names=ast.literal_eval(one('^names=(.*)$',launch.decode()))
        need(names==(stage/'batch157/selectors.txt').read_text().splitlines(), 'original selectors')
        need('selected '+str(n) in t, 'count')
        receipt['batch_selectors']=names
    if label=='batches':
        receipt['tree_record']=list(one(r'^tree-candidate (\w+) (\w+) (\w+)$',t))
        matches=re.findall(r'^run batches-test-(\d+) (\d+) (\w+) (.*?) \d{4}-\d\d-\d\dT\d+:\d+:\d+Z',t,re.S|re.M)
        need(len(matches)==n,'raw excerpt count')
        attempts=[]
        logs={}
        for j,rc,digest,payload in matches:
            need(sha(payload.encode())==digest,'complete output recovered')
            key='batches-test-'+j
            attempts.append(dict(label=key,argv=[names[int(j)],'--exact','--nocapture','--test-threads=1'],
                file=key+'.log',binary=binary,sha256=obj,rc=int(rc),bytes=len(payload.encode()),output_sha256=digest))
            logs[key+'.log']=payload
        a=''.join(json.dumps(row,sort_keys=True)+'\n' for row in attempts)
        data=json.dumps(dict(attempts=a,sha=sha(a.encode()),logs=logs),sort_keys=True).encode()
        return receipt, data
    return receipt,None


def capture(stage, with164=True):
    inputs, chain=source(stage)
    archives={}
    runs={}
    for k,file,job,prog,label,marker,n in [
        ('149','restore153.zb64','desktop-s149run','redo148/desktopRun.py','restore','case',29),
        ('157','selected157.json','rog-s157batch','batch157/run.py','batches','test',5),
        ('164','report164.zb64','desktop-s164joint','batch157/desktop164.py','report','test',17)]:
        if k=='164' and not with164:
            continue
        receipt,data=run_capture(stage,job,prog,label,marker,n)
        if data is None:
            data=(stage/'redo148'/file).read_bytes()
        decoded = zlib.decompress(base64.b64decode(data)) if file.endswith('.zb64') else data
        receipt['file']=file
        receipt['payload_sha256']=sha(decoded)
        receipt['file_sha256']=sha(data)
        receipt['calls_origin']='launcher stdout and selector list' if k=='157' else 'attempt journal and raw logs'
        if k!='157':
            seal='sealed '+str(len(data))+' '+sha(data)+' '+str(len(decoded))+' '+sha(decoded)
            candidates=[p for p in (stage/'logs').glob('desktop-s*.json')if seal.encode() in p.read_bytes()]
            need(len(candidates)==1,'capture seal '+k)
            found=get(candidates[0])
            need(found['exit']==0 and found['state']=='succeeded','capture complete')
            receipt['capture_output_sha256']=sha(found['output'].encode())
        archives[file]=data
        runs[k]=receipt
    return inputs, dict(chain=chain, runs=runs), archives
