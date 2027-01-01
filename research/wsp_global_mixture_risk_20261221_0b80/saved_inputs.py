"""Read only pinned pre-existing audit PMFs and the corresponding baseline PMFs."""
from collections import Counter
import encodings.cp437
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import zipfile

FILE_CAP=4<<20
EXPANDED_CAP=8<<20
OPEN_LOG=[]


def need(ok,reason):
    if not ok:raise ValueError(reason)


def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def unique(raw):
    need(len(raw)<=EXPANDED_CAP,'bounded decoded JSON')
    def pairs(items):
        out={}
        for key,value in items:
            need(key not in out,'unique JSON keys');out[key]=value
        return out
    def number(text):
        value=float(text);need(math.isfinite(value),'finite metadata number');return value
    def integer(text):
        need(len(text.lstrip('-'))<=4933,'metadata integer lexical bound');return int(text)
    return json.loads(raw,object_pairs_hook=pairs,parse_float=number,parse_int=integer,
        parse_constant=lambda _:need(False,'no nonfinite JSON'))


def fixed_file(ref,allowed):
    path=Path(ref['path'])
    need(str(path) in allowed and path.is_absolute() and '..' not in path.parts,'explicit input path')
    for part in (path,*path.parents):need(not part.is_symlink(),'no input path symlink')
    descriptor=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(descriptor)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and
             before.st_size==ref['bytes']<=FILE_CAP,'fixed regular input bounds')
        chunks=[];remaining=before.st_size
        while remaining:
            chunk=os.read(descriptor,min(65536,remaining))
            need(bool(chunk),'complete fixed input');chunks.append(chunk);remaining-=len(chunk)
        after=os.fstat(descriptor)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),'stable input descriptor')
    finally:os.close(descriptor)
    raw=b''.join(chunks)
    need(pin(raw)=={k:ref[k] for k in ('bytes','sha256')},'complete input SHA/length')
    need(len(OPEN_LOG)<128,'bounded input read log')
    OPEN_LOG.append(dict(path=str(path),**pin(raw)))
    return raw


def archive(raw):
    z=zipfile.ZipFile(io.BytesIO(raw))
    names=z.namelist()
    need(1<=len(names)<=1024 and len(names)==len(set(names)),'bounded unique ZIP namespace')
    return z


def member(z,name,cap=EXPANDED_CAP):
    info=z.getinfo(name)
    need(not info.is_dir() and not info.flag_bits&1 and 0<=info.file_size<=cap and
         0<=info.compress_size<=FILE_CAP,'bounded ordinary member')
    with z.open(info) as f:raw=f.read(cap+1)
    need(len(raw)==info.file_size<=cap,'complete member without expansion overrun')
    return raw


def gunzip(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:expanded=f.read(EXPANDED_CAP+1)
    need(len(expanded)<=EXPANDED_CAP,'bounded complete gzip body')
    return expanded


def baseline(z,ref):
    need(re.fullmatch(r'objects/[0-9a-f]{64}',ref['object']) and
         ref['object']=='objects/'+ref['sha256'],'content-addressed baseline PMF member')
    raw=member(z,ref['object'])
    need(pin(raw)=={k:ref[k] for k in ('bytes','sha256')},'baseline compressed bytes')
    expanded=gunzip(raw);obj=unique(expanded)
    return obj['payoff'],dict(compressed=pin(raw),expanded=pin(expanded),object=ref['object'])


def load_all(index):
    need(index['worlds']==305 and len(index['batches'])==20,'fixed 305/20 input axis')
    allowed={row[role]['path'] for row in index['batches'] for role in ('batch','payload','audit')}
    need(len(allowed)==60,'sixty exact allowed files')
    cases=[]
    for ordinal,refs in enumerate(index['batches']):
        need(refs['batch_index']==ordinal,'fixed input batch order')
        batch=unique(fixed_file(refs['batch'],allowed))
        payload=archive(fixed_file(refs['payload'],allowed))
        audit=archive(fixed_file(refs['audit'],allowed))
        report=unique(member(audit,'BATCH_RESULT.json',256<<10))
        need(batch['phase']==report['phase']=='audit' and
             batch['batch_index']==report['batch_index']==ordinal and
             report['all_declared_cases_recorded'],'complete original audit')
        need(len(batch['cases'])==len(report['cases'])==min(16,305-16*ordinal),'full batch cardinality')
        need(set(audit.namelist())=={'BATCH_RESULT.json',*(r['member'] for r in report['cases'])},
             'complete original output-only namespace')
        for declared,record in zip(batch['cases'],report['cases']):
            need(declared['index']==record['index']==len(cases) and
                 declared['case_id']==record['case_id'],'original world axis')
            raw=member(audit,record['member'])
            need(pin(raw)==record['compressed'],'original audit compressed bytes')
            expanded=gunzip(raw)
            need(len(expanded)==record['raw_json_bytes'],'original audit decoded size')
            obj=unique(expanded)
            for name in ('index','case_id','group','split','source_stage'):
                need(obj[name]==declared[name],'audit/input identity: '+name)
            need(obj['split'] in ('old','train','validation','iid','ood'),'declared fixed split axis')
            pmfs={};bindings={}
            for law in ('learned','independent'):
                pmfs[law]={'candidate':obj['laws'][law]['chosen']['payoff']}
                bindings[law]={'candidate':dict(compressed=pin(raw),expanded=pin(expanded),member=record['member'])}
                for label,stem in (('e6','e6'),('r3','r3'),('C','joint_C')):
                    values,bound=baseline(payload,declared['evaluation_files'][stem+'_'+law+'_pmf'])
                    pmfs[law][label]=values;bindings[law][label]=bound
            cases.append(dict(index=obj['index'],case_id=obj['case_id'],group=obj['group'],
                              split=obj['split'],pmfs=pmfs,bindings=bindings))
        payload.close();audit.close()
    need(len(cases)==305 and len({r['case_id'] for r in cases})==305,'complete unique world identities')
    need(Counter(r['split'] for r in cases)==dict(old=1,train=16,validation=16,iid=136,ood=136),
         'complete original split cardinalities')
    need(Counter(r['group'] for r in cases)==dict(development177=177,previous_validation64=64,new_confirmation64=64),
         'complete original group cardinalities')
    return cases
