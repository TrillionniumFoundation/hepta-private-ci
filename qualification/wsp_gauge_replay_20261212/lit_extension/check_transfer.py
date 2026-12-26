"""Post-hoc deployment thresholds, seed-level summaries and fixed-program checks."""
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

if __name__=='__main__':
    out=Path('results')
    plan=json.loads((out/'selected.json').read_text())
    assert plan['program']==hashlib.sha256(Path('transfer.py').read_bytes()).hexdigest()
    assert plan['dependency']==hashlib.sha256(Path('../lit_work/public_repair.py').read_bytes()).hexdigest()
    rows=list(csv.DictReader((out/'transfer.csv').open()))
    assert len(rows)==len(plan['rows'])==21*6
    for row,pr in zip(rows,plan['rows']):
        assert all(row[k]==str(v) for k,v in pr.items())
        if row['target']!='-1':
            assert row['detected']==row['target']
        if row['choice']=='':
            assert abs(float(row['delta']))<1e-10
    for case in {r['case'] for r in rows}:
        part=[r for r in rows if r['case']==case]
        assert len(set(r['method'] for r in part))==6
        assert len(set(r['model_hash'] for r in part))==1
    methods=sorted({r['method'] for r in rows})
    with (out/'sensitivity.csv').open('w',newline='') as outcsv:
        writer=csv.writer(outcsv)
        writer.writerow(['method','threshold_pp','accepted','success','mean_gain_pp','accepted_healthy'])
        for m in methods:
            us=[r for r in rows if r['method']==m and r['target']!='-1']
            clean=[r for r in rows if r['method']==m and r['target']=='-1']
            for threshold in (0.,.5,1.):
                def passed(r):
                    return bool(r['choice']) and round(float(r['validation_gain_pp']),9)>=threshold
                approved=[r for r in us if passed(r)]
                ok=[r for r in approved if r['success']=='True' and round(float(r['delta']),9)>=threshold]
                writer.writerow([m,threshold,len(approved),len(ok),
                    sum(float(z['delta']) for z in approved)/len(us),sum(passed(z) for z in clean)])
    with (out/'subgroups.csv').open('w',newline='') as outcsv:
        writer=csv.writer(outcsv)
        writer.writerow(['group','value',*methods])
        for key in ['target','seed','dataset']:
            for value in sorted({r[key] for r in rows}):
                s=[r for r in rows if r[key]==value and r['target']!='-1']
                if s:
                    writer.writerow([key,value,*[np.mean([float(r['delta']) for r in s if r['method']==m]) for m in methods]])
    print('Checked all 21 source identities, 126 selected candidates and target diagnoses.')
