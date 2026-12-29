"""Paired evaluation for 13 development excerpts and 16 locked new documents."""
import sys,resource,time,tempfile,json
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
import numpy as np
from ..byte_memory_20261229.read import source,reference,need,LAGS
from ..byte_panel_20261229.panel import DOC as PRIOR
from .field import Field,stream,ARMS,fingerprint

DOC=Path(__file__).resolve().parents[3]/'research/hcsn_byte_retention_20261229'
LOCK=PRIOR.with_name('hcsn_byte_physical_20261229')/'LOCK.json'
PINS={'PLAN.md':'fb580a0f67ea3ba014151f8a605c27c7f092fc5f76f59d4765918a052e7b2671',
      'HELD.md':'f13177bbf2df2855fa059e1ab48d3bf3f25d4614124a969dd8abb3d9fc883b00',
      'LOCK.json':'1f77d60835dacca0e49c084622b268cd9ac68745bcf0684f2f937ea9860fe731'}


def pins():
    for k,v in PINS.items():
        f=LOCK if k=='LOCK.json' else DOC/k
        need(fingerprint(f.read_bytes())==v,k)
    return json.loads(LOCK.read_bytes())


def records(mode,loc,lock):
    if mode=='dev':
        old=json.loads((PRIOR/'RECORDS.json').read_bytes())['files']
        need(len(old)==13,'panel')
        for key,v in old.items():
            text=(loc/key).read_bytes()
            need(fingerprint(text)==v['digest'] and len(text)==v['n']+1,'source')
            offsets=list(range(0,len(text)-384,385))
            spans=[text[j:j+385] for j in offsets]
            yield key,Path(key).stem,offsets,spans,[text],v['digest'],v
        return
    need(mode=='held','mode')
    buf=loc.read_bytes()
    need(len(buf)==lock['byte_count'] and fingerprint(buf)==lock['sha256'],'archive')
    with ZipFile(BytesIO(buf)) as z:
        books=lock['books']
        need(len({b['path'] for b in books})==len(books)==16,'selection')
        for entry in books:
            key=entry['path']
            need(z.namelist().count(key)==1,'member')
            text=z.read(key)
            need(len(text)==entry['bytes'] and fingerprint(text)==entry['sha256'],'identity')
            offsets=entry['event']
            ordered=sorted(offsets+entry['physical'])
            need(len(offsets)==48 and len(ordered)==52 and offsets==sorted(offsets) and
                 ordered[0]>=0 and ordered[-1]+385<=len(text) and
                 all(a+385<=b for a,b in zip(ordered,ordered[1:])),'offset')
            spans=[text[j:j+385] for j in offsets]
            yield key,entry['group'],offsets,spans,spans,entry['sha256'],None


def blocks(model,docs):
    a=[]
    for data in docs:
        for i in range(0,len(data)-1,256):
            a.append(stream(model,data[i:i+257]))
    return np.vstack(a)


def score(model,spans,docs):
    whole=blocks(model,docs)
    cases={str(j):[] for j in LAGS}
    for i,b in enumerate(spans):
        arr=np.stack([stream(model,b[64:],pref) for pref in (b[:64],spans[i-1][:64],b'')])
        need(arr.shape==(3,320,len(ARMS)) and
             np.array_equal(arr[0,5:,0],arr[1,5:,0]) and np.array_equal(arr[0,5:,0],arr[2,5:,0]),'history')
        for t in LAGS:
            cases[str(t)].append(arr[:,t:t+64,:].mean(axis=1).tolist())
    return dict(n=len(whole),whole=whole.mean(0).tolist(),cases=cases)


def compare_prior(row,prior):
    raw=(PRIOR/prior['cases']).read_bytes()
    need(fingerprint(raw)==prior['case_hash'],'prior')
    cases=json.loads(raw)
    whole=np.array([prior['mean'][k] for k in ARMS[:4]])
    need(len(cases)==4 and row['n']==prior['n'] and
         np.array_equal(whole,np.asarray(row['whole'][:4])),'prior whole')
    for k,s in cases.items():
        need(np.array_equal(np.asarray(s)[:,:,:4],np.asarray(row['cases'][k])[:,:,:4]),'prior paired')


def write(path,payload):
    b=(json.dumps(payload,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+'\n').encode()
    with path.open('xb') as f:f.write(b)
    return fingerprint(b)


def run(mode,base,loc,out):
    lock=pins()
    start=time.monotonic()
    cpu=time.process_time()
    out.mkdir(exist_ok=False)
    ref=source(base,11)[:8]
    tab=reference(ref)
    meta=[]
    with tempfile.TemporaryDirectory() as d:
        m=Field(tab,Path(d))
        built=time.monotonic()-start
        for i,(key,group,pos,spans,docs,digest,old) in enumerate(records(mode,loc,lock)):
            need(len(spans)>=2 and all(len(x)==385 for x in spans),'windows')
            match=sum(any(x in a for a in ref) for x in spans)
            row=score(m,spans,docs)
            if old is not None:compare_prior(row,old)
            name=f'{i:02d}.json'
            item=dict(key=key,group=group,identity=digest,offsets=pos,overlap=match)
            casehash=write(out/name,dict(**item,**row,arms=ARMS))
            meta.append(dict(**item,cases=name,sha256=casehash,n=row['n']))
            print(mode,i+1,len(pos),row['n'],flush=True)
    n=sum(v['n']+len(v['offsets'])*960 for v in meta)
    need(m.issued==n and m.gain_calls==m.h.n[0] and m.spikes==m.h.n[1],'traffic')
    data=dict(mode=mode,pins=PINS,arms=ARMS,files=meta,issued=m.issued,
          reference_keys=len(tab),key_sha256=m.key_sha,coefficients=m.scalar_count,
          gain_sha256=m.gain_sha,clocks_sha256=m.h.weights,compiled=[m.h.receipt,m.receipt],
          max_live_transitions=m.max_rows,spikes=m.spikes,queries=m.h.n[0],mass_calls=m.gain_calls,
          max_trace=m.h.peak,max_nll_error=m.max_error,mean_nll_error=m.total_error/m.issued,
          cpu_seconds=time.process_time()-cpu,elapsed=time.monotonic()-start,build_seconds=built,
          rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    write(out/'INDEX.json',data)
    return data


if __name__=='__main__':
    run(sys.argv[1],*map(Path,sys.argv[2:]))
