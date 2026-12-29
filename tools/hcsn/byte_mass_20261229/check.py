"""Post hoc receipt consistency, independent of any paths to the original zip or compiler."""
import json,sys,re
from pathlib import Path
import numpy as np
from .bank import DOC,UNIVERSAL,FILE,LOCKS,lower,verify_files,LABELS,need,RANGE,SRC,fingerprint


def read(path):
    return json.loads(path.read_bytes())


def audit(folder):
    verify_files()
    py=read(folder/'PYTHON.json')
    need(tuple(py['arms'])==LABELS,'interface')
    out={}
    accumulated=[]
    for mode in LOCKS:
        base=folder/mode
        u=read(UNIVERSAL/mode/'INDEX.json')
        m=read(base/'INDEX.json')
        n=len(u['files'])
        need(m['files']==n and m['locks']==LOCKS and m['proof']==lower(),'prior')
        need(m['mode']==mode and m['pulse']==u['compiled'],'kernel')
        need(m['traffic']['vectors']==FILE*n==u['traffic']['reads'] and
             m['traffic']['layers']==u['traffic']['emits'],'stage')
        need(m['labels']==list(LABELS)+['mass'],'labels')
        need(m['build']['source']==fingerprint((SRC/'mass.hepta').read_bytes()) and
             m['build']['cpp']==fingerprint((SRC/'cold.cpp').read_bytes()),'kernel sources')
        a=py['panels'][mode]
        need(a['issued']==FILE*n and a['means']==n*193*4 and
             a['maximum']==max(max(v['peak']) for v in a['rows'])<2e-13,'python')
        records=[]
        for i,item in enumerate(u['files']):
            r=read(base/f'{i:02d}.json')
            records.append(r)
            source=item['source']
            need(r['language']==source['language']==a['rows'][i]['language']
                 and r['group']==source['group'],'identity')
            need(r['vectors']==FILE and r['bytes']==64*FILE and r['outputs']==FILE*256,'size')
            need(r['layers']>=r['nonzero_foreground']>=FILE and
                451<=r['min_prior']<=r['max_prior']<=RANGE and
                1<=r['min_mass']<=r['max_mass']<=RANGE*1024,'domain')
            need(all(re.fullmatch(r'[0-9a-f]{64}',r[k]) for k in ('weight_sha256','response_sha256')),'digest')
            l=read(UNIVERSAL/mode/item['cases'])
            diff=np.abs(np.asarray(r['full'])-np.asarray(l['whole'])[
                [l['arms'].index(k) for k in (*LABELS,'native')]])
            need(np.all(diff<=np.asarray(r['largest_mean_delta'])),'full loss')
        accumulated.extend(records)
        for key,v in m['traffic'].items():need(v==sum(r[key] for r in records),key)
        peak=np.max([r['largest_mean_delta'] for r in records],axis=0)
        need(peak.tolist()==m['largest_mean_delta'] and np.max(peak[:4])<2e-11
            and peak[4]<3e-7,'maximum')
        need(m['min_prior']==min(v['min_prior'] for v in records),'residual')
        need(m['max_delta']==max(v['largest_target_delta'] for v in records) and
             m['mean_delta']==sum(v['sum_delta'] for v in records)/m['traffic']['vectors'],'errors')
        need(m['mean_loss']==np.mean([v['full'] for v in records],axis=0).tolist(),'means')
        out[mode]=dict(traffic=m['traffic'],python_mean_error=a['maximum'],means=a['means'],
                       max_delta=m['max_delta'],largest_mean_delta=m['largest_mean_delta'])
    return dict(panels=out,files=len(accumulated),prior_lower=lower()['prior_lower'],
            min_prior=min(r['min_prior'] for r in accumulated),min_mass=min(r['min_mass'] for r in accumulated),
            max_target_error=max(r['largest_target_delta'] for r in accumulated),
            totals={k:sum(r[k] for r in accumulated) for k in
                    ('vectors','bytes','layers','outputs','nonzero_foreground')},
            max_native_mean_error=max(r['largest_mean_delta'][4] for r in accumulated),
            max_cpp_expert_mean_error=max(max(r['largest_mean_delta'][:4]) for r in accumulated))


if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv)>1 else DOC),indent=2,allow_nan=False))
