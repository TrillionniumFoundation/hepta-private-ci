"""Read-only recapture of the fixed local records without executing the launchers."""
import ast
import base64
import hashlib
import json
import re
import runpy
import zlib
from pathlib import Path

P='trillionnium/crates/trnm-data-availability/src/cell/discovery/'
D=P+'directory.rs'
T=P+'tests.rs'


def need(ok,msg):
    if not ok:
        raise ValueError(msg)


def get(p):
    return json.loads(p.read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def one(pattern,text):
    values=re.findall(pattern,text,re.M)
    need(len(values)==1,pattern)
    return values[0]


def sources(stage):
    v=runpy.run_path(str(stage/'bind146/verify.py'))
    proof,h,_=v['envelope']()
    idx=v['replay'](proof['index'],h)['keep144']
    git_tree=v['git_tree']
    tip=list(v['TIP'])
    for tag in ('select154','batch157','order165','resume174'):
        pub=get(stage/(tag+'-published.json'))
        need(tip==[pub['parent'],pub['ancestor']] and pub['dest']==pub['after'],'published chain')
        (path,blob),=pub['files']
        idx[path]=['100644',blob,1]
        need(git_tree(idx)==pub['tree'],'published tree')
        tip=[pub['dest'],pub['tree']]
    files={D:stage/'first154/formatted.rs', T:stage/'disc137/tests.rs',
       P+'transport.rs':stage/'disc137/transport.rs', P+'directory_wait.rs':stage/'disc137/directory_wait.rs',
       P+'timing_probe.rs':stage/'discovery124/diagnostic/parent'/P/'timing_probe.rs'}
    raw={name:p.read_text()for name,p in files.items()}
    for name,value in raw.items():
        need(idx[name]==['100644',v['oid']('blob',value.encode()),1],name)
    raw['candidate']= (stage/'announce175/formatted.rs').read_text()
    raw['traced']=(stage/'announce175/tests.rs').read_text()
    parents={''}
    for name in raw:
        bits=name.split('/')
        parents.update('/'.join(bits[:i])for i in range(1,len(bits)))
    short,groups={},{}
    for path,r in idx.items():
        if path.rpartition('/')[0] in parents:
            short[path]=r
            continue
        bits=path.split('/')
        i=next(i for i in range(1,len(bits))if '/'.join(bits[:i])not in parents)
        groups.setdefault('/'.join(bits[:i]),{})['/'.join(bits[i:])]=r
    for path,records in groups.items():
        short[path]=['40000',git_tree(records),sum(x[2]for x in records.values())]
    need(git_tree(short)==tip[1],'root')
    return dict(index=short,raw=raw,baseline=tip)


def receipt(stage,tag):
    rec=get(stage/'logs'/(tag+'-succeeded.json'))
    need(rec['exit']==0 and rec['state']=='succeeded' and rec['job_id']==(stage/'runs'/(tag+'.job')).read_text().strip(),'job '+tag)
    return rec['output']


def record(stage,tag,program):
    text=receipt(stage,tag)
    starter=(stage/'runs'/(tag+'.py')).read_bytes()
    snippet=(stage/program).read_bytes()
    need(starter.endswith(snippet),'launch source')
    code=snippet.decode()
    need("'--exact','--nocapture','--test-threads=1'" in code and
         "['--ignored']if case.endswith('consumer_process_restart')" in code,'ignored')
    meta=dict(wrapper_exit=0,launcher=sha(snippet),task=sha(starter),output=sha(text.encode()))
    meta['calls']=[dict(label=name,exit=int(rc),sha256=h,size=int(size),end=time)
        for name,rc,h,size,time in re.findall(r'^run (\S+) (\d+) (\w+) (?:bytes|size) (\d+) (\S+)$',text,re.M)]
    return code,text,meta


def capture(stage):
    source=sources(stage)
    code,text,meta=record(stage,'rog-s177trace','paired177/run.py')
    meta['programs']=dict(ast.literal_eval(one('^programs (.+)$',text)))
    meta['roots']=re.findall(r'^tree (\w+) 5694 36222$',text,re.M)
    meta['trace']={x:[y,z]for x,y,z in re.findall(r'^traced (\w) (\w+) (\w+)$',text,re.M)}
    meta['gates']={x:[int(rc),int(n),h]for x,rc,n,h in re.findall(r'^([AB]-dev|[AB]-fmt|staged-[AB]|build-[AB]) (\d+) (\d+) (\w+) ',text,re.M)}
    meta['counts']=ast.literal_eval(one('^counts (.+)$',text))
    meta['ready']={x:dict(binary=b,sha256=h,roster=m,size=int(n))for x,b,h,m,n in re.findall(r'^ready ([AB]) (\S+) (\w+) (\w+) (\d+)$',text,re.M)}
    meta['schedule']=ast.literal_eval(one('^schedule=(.+)$',code))
    meta['controls']=[l.strip() for l in code.splitlines() if l.startswith(('args=', 'os.nice(', 'for row,order',' for i in range(3):','  case=','  for key in order:', '   if key.islower():', '   else:os.environ.pop','   result=original('))]
    patch=ast.literal_eval(one(r'^trace=(.+)\.encode\(\)$',code))
    need(patch==(stage/'announce175/trace.patch').read_text(),'patch')
    source['trace_patch']=patch
    prior={}
    for label,job,suffix in [('A','rog-s174dual','batches'),('B','rog-s175plan','first'),('179','desktop-s164joint','report')]:
        out=receipt(stage,job)
        fn,h,m,size=one(r'^ready '+suffix+r' (\S+) (\w+) (\w+) (\d+)$',out)
        terminal,tree=one(r'^terminal (\d+) (\w+)\s*$',out)
        prior[label]=dict(binary=fn,sha256=h,roster=m,size=int(size),tree=tree,terminal=int(terminal),
                          codes=json.loads(one('^codes (.+)$',out)),output=sha(out.encode()))
    controls,post,desktop=record(stage,'desktop-s179post','paired177/post.py')
    desktop['background']=[dict(when=x,bytes=int(a),items=int(b),tests=int(c),sha256=h,free=int(f),utc=ts)
        for x,a,b,c,h,f,ts in re.findall(r'^background (\w+) (\d+) (\d+) (\d+) (\w+) (\d+) (\S+)$',post,re.M)]
    desktop['controls']=[l.strip() for l in controls.splitlines() if l.startswith(('for i,code',' trace=i',' if trace:', ' else:os.environ.pop', 'assert git(\'write-tree', 'assert pin(x.read_bytes())'))]
    desktop['codes']=json.loads(one('^codes (.+)$',post))
    desktop['terminal']=int(one(r'^terminal (\d+)$',post))
    old=get(stage/'native164/result.json')['by_run']['164']
    need(old['binary_sha256']==prior['179']['sha256'] and old['tree']==prior['179']['tree'],'164 binary')
    desktop['reference']=[r for r in old['cases'] if r['index'] in (14,15,16)]
    desktop['manifest164']=sha((stage/'native164/SHA256SUMS').read_bytes())
    files,originals={},{}
    for tag,file,rawjob in [('175','announce175/first175.zb64','rog-s175rawfirst'),('177','paired177/raw177.zb64','rog-s177raw'),
                            ('179','paired177/probe179.zb64','desktop-s179rawprobe')]:
        arc=(stage/file).read_bytes()
        payload=zlib.decompress(base64.b64decode(arc.strip(),validate=True))
        seal=receipt(stage,rawjob).strip()
        expected=(f'seal {sha(arc)} {len(arc)} {sha(payload)} {len(payload)}' if tag=='177'
                  else f"length {len(json.loads(payload)['logs'])}\nsealed {len(arc)} {sha(arc)} {len(payload)} {sha(payload)}")
        need(seal==expected,'seal '+tag)
        originals[tag]=seal
        files[tag]=arc
    return source,dict(controllers=prior,paired=meta,desktop=desktop,seals=originals),files
