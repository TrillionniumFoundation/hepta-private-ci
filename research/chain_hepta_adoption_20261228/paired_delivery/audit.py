"""Independently recompute the local evidence references and three adoption snapshots."""
import hashlib
import json
import math
from pathlib import Path
import sys
from statistics import fmean


def need(ok,key):
    if not ok:
        raise ValueError(key)


def h(b):
    return hashlib.sha256(b).digest()


def h64(b):
    return hashlib.sha512(b).digest()


def raw(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


def read(p):
    return json.loads(p.read_bytes())


def snapshot(policy,i,selected,history):
    v=b'\0' if selected is None else b'\1'+selected
    return b'TAS1'+policy+i.to_bytes(8,'big')+v+history


def close(one,two):
    need(math.isclose(one,two,abs_tol=1e-13,rel_tol=1e-13),'matched ratios')


def compare(rows,ref):
    results=[]
    for j,(name,n,windows) in enumerate([('dsads',8,9120),('mhealth',10,2681)]):
        a,b=[r['result']['tasks'][name] for r in rows]
        counts=a['counts']
        need(counts==b['counts'] and sum(counts)==windows and len(counts)==n,'support')
        for table,kind in [(a,'initial'),(b,'selected')]:
            records=table['records']
            keys=[f'{i}_hcsn_full_seed{s}_{kind}'for i in range(n//2)for s in range(3)]
            need(keys==[v['key']for v in records],'oracle rows')
            for p in range(n//2):
                for s in range(3):
                    item=records[p*3+s]
                    need(item['windows']==sum(counts[2*p:2*p+2]),'per-fold support')
                    need(item['correct']==sum(table['hits'][s][2*p:2*p+2]),'per-fold score')
                    need(all(len(bytes.fromhex(item[k]))==32 for k in ('features','logits')),'array pins')
        delta=[[float(v-u)/total for u,v,total in zip(old,new,counts)] for old,new in zip(a['hits'],b['hits'])]
        people=list(map(fmean,zip(*delta)))
        seeds=list(map(fmean,delta))
        omit=[fmean(people[:i]+people[i+1:])for i in range(n)]
        measured=ref['parts'][j]
        need(measured['name']==name and len(people)==len(measured['person'])==n and
             len(seeds)==len(measured['seeds'])==3,'compare split')
        for want,actual in zip(people+seeds+[fmean(people)],measured['person']+measured['seeds']+[measured['mean']]):
            close(want,actual)
        ok=min([fmean(people),*seeds,*omit])>0
        need(measured['pass']==ok,'criterion')
        results.append(dict(dataset=name,windows=windows,people=n,delta=fmean(people),seeds=seeds,
                            min_loo=min(omit),max_loo=max(omit),passes=ok))
    need([d['passes'] for d in results]==[True,False] and not ref['positive_on_both'],'replay scope')
    return results

def check_run(p):
    pins=read(p/'pins.json')
    cat=read(p/'catalog.json')
    cold=read(p/'evaluate.json')
    hot=read(p/'reopen.json')
    trials=[read(p/f'trial{i}.json')for i in range(2)]
    need(cold['initial']and not hot['initial'],'phases')
    for k in ['guarded','comparison','decisions']:
        need(cold[k]==hot[k],k)
    refs=[]
    for i,t in enumerate(trials):
        v=cat[i]
        need(t['task']==h(f'paired-trial-{i}'.encode()).hex()and t['v']==i,'task')
        need(t['model']==v['closure']and t['configuration']==v['env']==cat[0]['env'],'closure')
        need(t['result']['state']==('initial','selected')[i]and t['result']['members']==27,'model')
        files={q['name']:{'bytes':q['bytes'],'sha256':q['sha256']}for q in t['files']}
        need(files==pins['files'][i]and len(files)==5,'pins')
        inputs=[dict(study=k,reference=pins['inputs'][k],body=files,candidate=v['id']) for k in ['dsads','mhealth']]
        evaluation=h64(raw(inputs))
        reproduction=h64(raw(t))
        info=b'TCE1'+b'\1'+evaluation+b'\1'+reproduction+b'\0\0'
        refs.append(h64(b'TRNM/Cell/CandidateEvidenceReferences/v1\0'+info))
    need(cold['refs']==[r.hex()for r in refs] and not hot['refs'],'two observations')
    changes=compare(trials,cold['comparison'])
    prior=(p/'floor0.bin').read_bytes()
    policy=prior[4:68]
    need(prior==snapshot(policy,0,None,h64(b'TRNM/Cell/LocalAdoptionInitial/v1\0'+policy)),'initial')
    # Reuse the emitted decimal representation of the independently checked comparison.
    text=(p/'evaluate.json').read_text()
    start=text.index('"comparison":')+len('"comparison":')
    doc,end=json.JSONDecoder().raw_decode(text,start)
    need(doc==cold['comparison'],'comparison')
    ids=[bytes.fromhex(x['id'])for x in cat]
    need(len(cold['decisions'])==3,'decisions')
    for j,(action,k) in enumerate([('Adopt',0),('Defer',1),('Retain',0)]):
        key=h(f'local-transfer-review-{j}'.encode())
        evidence=h64(b'TRNM/Cell/LocalCandidateEvidenceSet/v1\0'+ids[k]+refs[k])
        body='{"comparison":'+text[start:end]+',"decision":'+str(j)+',"evidence":"'+refs[k].hex()+'"}'
        review=h64(body.encode())
        wire=b'TAD1'+key+len(prior).to_bytes(2,'big')+prior+bytes([j+1])+ids[k]+review
        hist=h64(b'TRNM/Cell/LocalAdoptionDecision/v1\0'+wire+evidence+b'\1'+ids[0])
        after=snapshot(policy,j+1,ids[0],hist)
        receipt=dict(action=action,candidate=ids[k].hex(),evidence=refs[k].hex(),floor=after.hex(),
                     index=j,request=key.hex(),review=review.hex(),set=evidence.hex())
        need(receipt==cold['decisions'][j],f'decision {j}')
        need(after==(p/f'floor{j+1}.bin').read_bytes(),'saved state')
        prior=after
    used=cold['guarded']
    need(used['task']==h(b'post-review-local-evaluation').hex() and used['v']==0,'kept origin')
    for k in ['files','model','configuration','logical','bytes','distinct']:
        need(used[k]==trials[0][k],'selected payload')
    need(used['result']['wire']==trials[0]['result']['wire'] and used['result']['members']==2,'selected outputs')
    n=0
    for name in ['dsads','mhealth']:
        expected=trials[0]['result']['tasks'][name]
        actual=used['result']['tasks'][name]
        need(actual['records']==expected['records'][:1],'guarded recomputation')
        need(actual['hits']==[expected['hits'][0][:2]]and actual['counts']==expected['counts'][:2],'held out')
        n+=sum(actual['counts'])
    need(len(cold['transfers'])==len(hot['transfers'])==3,'transfer phases')
    flow=[t['fetch']for t in cold['transfers']]
    need(all(t['attempts']==t['served'] for t in flow),'provider accounting')
    need(all(t['fetch']is None for t in hot['transfers']),'reopen')
    need(sum(t['bytes'] for t in flow)==cold['transfers'][-1]['resident'],'cold storage')
    return dict(support=changes, native_decisions=3, replayed_decisions=3,
        comparisons=sum(t['result']['members'] for t in trials),
        prediction_rows=sum(3*d['windows']for d in changes)*2,consumed_per_open=n,
        logical=[t['logical']for t in trials],resident=[t['bytes']for t in trials],
        distinct=[t['distinct']for t in trials],network={k:sum(t[k]for t in flow)for k in ('bytes','chunks','attempts','rx')},
        initial_kept=True,settled=False)


if __name__=='__main__':
    print(json.dumps(check_run(Path(sys.argv[1])),indent=1,sort_keys=True,allow_nan=False))
