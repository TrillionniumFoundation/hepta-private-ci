"""Read-only capture from an existing local audit directory. Uses no remote service."""
import ast
import base64
import zlib
import hashlib
import json
import re
import runpy
from pathlib import Path

P='trillionnium/crates/trnm-data-availability/src/cell/'
BATCH=P+'version_retention/tests/shard_plan_capacity.rs'
ORDER='trillionnium/crates/trnm-pon-node/src/store/growth/tests/confirmation.rs'
STEPS={'170': ('s170dual','resume170/run.py','resume170/dual.rs'),
       '174': ('s174dual','resume170/run174.py','resume170/dual174.rs'),
       '176': ('s176busy','busy176/run.py','busy176/append.rs')}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def one(regex, text):
    hits=re.findall(regex,text,re.M)
    need(len(hits)==1,regex)
    return hits[0]


def get(p):
    return json.loads(p.read_bytes())


def source(stage):
    b=runpy.run_path(str(stage/'bind146/verify.py'))
    proof,h,_=b['envelope']()
    idx=b['replay'](proof['index'],h)['keep144']
    prior=list(b['TIP'])
    refs={}
    for key in ('select154','batch157','order165','resume174','busy176'):
        pub=get(stage/(key+'-published.json'))
        need(prior==[pub['parent'],pub['ancestor']] and pub['dest']==pub['after'],'chain '+key)
        (path,blob),=pub['files']
        review=get(stage/(key+'-review.json'))
        need(review['state']=='succeeded' and review['exit']==0 and path+' '+blob in review['output'],'review '+key)
        idx[path]=['100644',blob,1]
        need(b['git_tree'](idx)==pub['tree'],'full tree '+key)
        prior=[pub['dest'],pub['tree']]
        if key=='batch157':
            original=dict(idx)
        if key in ('order165','resume174','busy176'):
            refs[key]=dict(published=pub,review=review['output'])
    files={BATCH:stage/'batch157/formatted.rs',
           P+'version_retention/tests.rs':stage/'capacity120/version_retention/tests.rs',
           P+'cache_wal.rs':stage/'capacity120/cache_wal.rs',
           P+'cache_wal_tests.rs':stage/'capacity120/cache_wal_tests.rs',
           P+'store.rs':stage/'four141/groups'/P/'store.rs',
           P+'network.rs':stage.parent/'preflight'/P/'network.rs'}
    raw={p:f.read_text() for p,f in files.items()}
    for path,text in raw.items():
        need(original[path]==['100644',b['oid']('blob',text.encode()),1],path)
    parents={''}
    for path in [*files,ORDER]:
        bits=path.split('/')
        parents.update('/'.join(bits[:i]) for i in range(1,len(bits)))
    collapsed, groups={},{}
    for path,record in original.items():
        if path.rpartition('/')[0] in parents:
            collapsed[path]=record
            continue
        bits=path.split('/')
        i=next(i for i in range(1,len(bits)) if '/'.join(bits[:i]) not in parents)
        groups.setdefault('/'.join(bits[:i]),{})['/'.join(bits[i:])]=record
    for name,items in groups.items():
        collapsed[name]=['40000',b['git_tree'](items),sum(x[2] for x in items.values())]
    need(b['git_tree'](collapsed)==refs['order165']['published']['ancestor'],'baseline')
    prior_pack=stage/'native164'
    refs['previous']=dict(manifest=sha((prior_pack/'SHA256SUMS').read_bytes()),
                          raw=sha((prior_pack/'report164.zb64').read_bytes()),
                          result=sha((prior_pack/'result.json').read_bytes()))
    # Reconstruct 170 only from the two known assertion edits. Both independent
    # file IDs and the full tree are checked against the original controller.
    version174=(stage/'resume170/formatted.rs').read_bytes()
    version176=(stage/'busy176/formatted.rs').read_bytes()
    version170=version174.replace(b'    assert!(boundary < total && boundary.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));\n',b'')
    version170=version170.replace(b'''        // The final group can be short. Only an unfinished prefix must
        // end at an eight-chunk boundary.
        assert!(count == total || count == boundary);
        if count != total {
            assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
        }
''',b'''        assert!(count.is_multiple_of(MAX_CHUNK_COMMIT_BATCH));
''')
    increments={}
    for key,before,after in [('170',raw[BATCH].encode(),version170),('174',raw[BATCH].encode(),version174),('176',version174,version176)]:
        need(after.startswith(before),'append only '+key)
        increments[key]=after[len(before):].decode()
    return dict(index=collapsed,raw=raw),refs,increments


def run(stage,key):
    label,script,unformatted=STEPS[key]
    job='rog-'+label
    status=get(stage/'logs'/(job+'-succeeded.json'))
    need(status['job_id']==(stage/'runs'/(job+'.job')).read_text().strip(),'controller')
    worker=(stage/'runs'/(job+'.py')).read_bytes()
    launch=(stage/script).read_text()
    need(worker.endswith(launch.encode()),'actual worker')
    before=ast.literal_eval(one(r"^with file.open\('a'\)as fd:fd.write\((.+)\)$",launch))
    need(before==(stage/unformatted).read_text(),'staged increment')
    lines=launch.splitlines()
    ops=[l.strip() for l in lines if l.startswith(('names=',' cmd=[str(path)','execute(label+\'-lint','lib=[',' execute(\'build-','args=','def lock():','assert len(names)==','codes=[original'))]
    need(len(ops)==10,'launch controls '+str(ops))
    out=status['output']
    binary,exe,roster,size=one(r'^ready batches (\S+) (\w+) (\w+) (\d+)$',out)
    tree,blob,file_hash=one(r'^tree-candidate (\w+) (\w+) (\w+)$',out)
    terminal,final=one(r'^terminal (\d+) (\w+)\s*$',out)
    counts,names=one(r'^selected (\d+) (.+)$',out)
    gates={}
    for gate in ['batches-dev','batches-rustfmt','batches-format','staged-batches','build-batches','batches-lint']:
        rc,length,digest=one('^'+gate+r' (\d+) (\d+) (\w+) ',out)
        gates[gate]=[int(rc),int(length),digest]
    bodies=[]
    records=[]
    matches=re.findall(r'^run batches-test-(\d+) (\d+) (\w+) (.*?) (\d{4}-\d\d-\d\dT\d+:\d+:\d+Z)',out,re.M|re.S)
    for i,rc,h,body,time in matches:
        need(sha(body.encode())==h,'complete recovered log')
        name=one(r'^test ([\w:]+) \.\.\.',body)
        records.append(dict(index=int(i),exit=int(rc),bytes=len(body.encode()),sha256=h,selector=name,finished=time))
        bodies.append(body)
    report=dict(state=status['state'],outer_exit=status['exit'],terminal=int(terminal),tree=tree,final=final,blob=blob,
                file_sha256=file_hash,binary=binary,binary_sha256=exe,roster_sha256=roster,roster_size=int(size),
                checkpoints=re.findall(r'^tree (\w+) 5694 36222$',out,re.M),controller_sha256=sha(out.encode()),
                launcher_sha256=sha(launch.encode()),worker_sha256=sha(worker),increment_sha256=sha(before.encode()),
                controls=ops,stages=gates,selected=int(counts),first_two=ast.literal_eval(names),
                codes=json.loads(one(r'^codes (.+)$',out)),calls=records)
    archive=(stage/Path(script).parent/('batches'+key+'.zb64')).read_bytes()
    payload=zlib.decompress(base64.b64decode(archive.strip(),validate=True))
    snap=get(stage/'logs'/('rog-s'+key+'rawbatches-succeeded.json'))
    seal='length '+str(len(bodies))+'\nsealed '+str(len(archive))+' '+sha(archive)+' '+str(len(payload))+' '+sha(payload)
    need(snap['exit']==0 and snap['state']=='succeeded' and snap['output'].strip()==seal,'sealed archive')
    j=json.loads(payload)
    need(len(j['logs'])==len(bodies) and all(j['logs']['batches-test-'+str(i)+'.log']==s
         for i,s in enumerate(bodies)),'stdout matches original')
    report['capture']=seal
    return report,archive,before


def capture(stage):
    data,refs,inc=source(stage)
    runs,logs={},{}
    data['unformatted']={}
    for tag in STEPS:
        runs[tag],logs[tag],data['unformatted'][tag]=run(stage,tag)
    return data,refs,inc,runs,logs
