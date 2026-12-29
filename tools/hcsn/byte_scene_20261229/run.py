"""Disjoint UDHR translations plus two explicitly developmental checks."""
import sys,json,time,resource,tempfile
from io import BytesIO
from zipfile import ZipFile
from pathlib import Path
import numpy as np
from ..byte_retention_20261229 import run as prior
from ..byte_memory_20261229.read import LAGS,source,reference,need
from .model import Model,stream,KEYS,fingerprint

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_scene_20261229'
PINS={'PLAN.md':'3cec91538a1bebafac5f3725a8e7fcb0767a753e851b6d62d51bc9e51cce9468',
      'LOCK.json':'518d2e4b48d8b369bdff2b2109062e4c144cf49d83e076377b0b608b9929f750'}


def pins():
    for k,h in PINS.items():
        need(fingerprint((DOC/k).read_bytes())==h,'lock')
    lock=json.loads((DOC/'LOCK.json').read_bytes())
    files=lock['files']
    need(len(files)==len({v['path'] for v in files})==len({v['language'] for v in files})==24,'language')
    need(len({v['group'] for v in files})==13,'groups')
    for v in files:
        starts=[1024+(v['bytes']-385-1024)*(2*j+1)//32 for j in range(16)]
        need(starts==v['starts'] and all(y-x>=385 for x,y in zip(starts,starts[1:])),
             'disjoint sampling')
    return lock


def translations(archive):
    lock=pins()
    buf=archive.read_bytes()
    need(len(buf)==lock['bytes'] and fingerprint(buf)==lock['sha256'],'archive')
    with ZipFile(BytesIO(buf)) as z:
        for f in lock['files']:
            name=f['path']
            need(z.namelist().count(name)==1,'member')
            text=z.read(name)
            need(len(text)==f['bytes'] and fingerprint(text)==f['sha256'],'language identity')
            spans=[text[j:j+385] for j in f['starts']]
            yield name,f['group'],f['starts'],spans,spans,f['sha256'],None


def score(model,spans,docs):
    whole=np.vstack([stream(model,data[i:i+257]) for data in docs for i in range(0,len(data)-1,256)])
    lags={str(k):[] for k in LAGS}
    for j,s in enumerate(spans):
        vals=np.stack([stream(model,s[64:],p) for p in (s[:64],spans[j-1][:64],b'')])
        need(vals.shape==(3,320,len(KEYS)) and np.all(vals[:,5:,0]==vals[:1,5:,0]),'prefix lengths')
        for k in LAGS:
            lags[str(k)].append(vals[:,k:k+64].mean(axis=1).tolist())
    return dict(n=len(whole),whole=whole.mean(axis=0).tolist(),lags=lags)


def crosscheck(row,prev):
    a=[0,1,2]
    b=[0,3,6]
    def diff(u,v):
        return float(np.max(np.abs(np.asarray(u)[...,a]-np.asarray(v)[...,b])))
    delta=max([diff(row['whole'],prev['whole'])]+[
              diff(row['lags'][str(k)],prev['cases'][str(k)]) for k in LAGS])
    need(delta<2.e-13,'prior means')
    return delta


def run(mode,base,inputs,out):
    start=time.monotonic()
    cpu=time.process_time()
    pins()
    out.mkdir(exist_ok=False)
    ref=source(base,11)[:8]
    tab=reference(ref)
    if mode=='udhr':
        data=translations(inputs)
    else:
        need(mode in ('dev','held'),'mode')
        old=json.loads((prior.DOC/mode/'INDEX.json').read_bytes())
        data=prior.records(mode,inputs,prior.pins())
    records=[]
    with tempfile.TemporaryDirectory() as scratch:
        m=Model(tab,Path(scratch))
        build=time.monotonic()-start
        for i,(key,group,starts,spans,docs,digest,_) in enumerate(data):
            need(all(len(b)==385 for b in spans),'extent')
            row=score(m,spans,docs)
            info=dict(key=key,group=group,sha256=digest,n=row['n'],offsets=starts,
                      overlap=sum(any(s in r for r in ref) for s in spans))
            if mode=='udhr':
                name=f'{i:02d}.json'
                h=prior.write(out/name,{**row,**info,'arms':KEYS})
                info.update(cases=name,case_sha256=h)
            else:
                z=old['files'][i]
                need(z['key']==key and z['identity']==digest and z['offsets']==starts and
                     z['n']==row['n'],'old sample')
                buf=(prior.DOC/mode/z['cases']).read_bytes()
                need(fingerprint(buf)==z['sha256'],'old cases')
                err=crosscheck(row,json.loads(buf))
                info.update(old_delta=err,whole=row['whole'],
                            means={k:np.asarray(v).mean(0).tolist() for k,v in row['lags'].items()})
            records.append(info)
            print(mode,len(records),len(spans),row['n'],flush=True)
    need(sum(r['n']+960*len(r['offsets']) for r in records)==m.stats['issued'],'targets')
    perf=dict(cpu_seconds=time.process_time()-cpu,elapsed=time.monotonic()-start,
        build_seconds=build,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    idx=dict(mode=mode,independent=mode=='udhr',pins=PINS,arms=KEYS,files=records,
             weights=m.info,compiled=m.receipt,traffic=m.stats,resources=perf)
    prior.write(out/'INDEX.json',idx)
    return idx


if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
