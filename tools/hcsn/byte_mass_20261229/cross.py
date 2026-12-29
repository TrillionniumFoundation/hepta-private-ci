"""Independent Python predictions against all four corresponding frozen arms."""
from time import process_time,monotonic
from pathlib import Path
import math,json,sys
from zipfile import ZipFile
import numpy as np
from .experts import NAMES,Experts
from .bank import UNIVERSAL,segments,ARMS,LAGS,verify_files,write,fingerprint,need


def trial(seq,prefix=b''):
    cell=Experts()
    for x in prefix:cell.consume(x)
    values=[]
    for j in range(len(seq)-1):
        cell.consume(seq[j])
        issued=cell.issue()
        prob=issued.observed(seq[j+1])
        values.append([-math.log(p) for p in prob])
    return np.asarray(values)


def run(archive,output):
    start=monotonic()
    cpu=process_time()
    verify_files()
    selection=[ARMS.index(k) for k in NAMES]
    metrics={}
    with ZipFile(archive) as z:
        for mode in ('new','dev'):
            idx=json.loads((UNIVERSAL/mode/'INDEX.json').read_bytes())
            need(idx['source']==fingerprint(archive.read_bytes()),'input')
            rows=[]
            for i,r in enumerate(idx['files']):
                data=segments(z,r['source'])
                b=(UNIVERSAL/mode/r['cases']).read_bytes()
                need(fingerprint(b)==r['sha256'],'case')
                saved=json.loads(b)
                full=np.vstack([trial(x[j:j+257]) for x in data for j in (0,256)]).mean(0)
                differences=[abs(full-np.asarray(saved['whole'])[selection])]
                for j,x in enumerate(data):
                    v=np.stack([trial(x[64:],p) for p in (x[:64],data[j-1][:64],b'')])
                    for lag in LAGS:
                        prior=np.asarray(saved['lags'][str(lag)][j])[:,selection]
                        differences.extend(abs(v[:,lag:lag+64].mean(1)-prior))
                need(len(differences)==193,'means')
                delta=np.max(differences,axis=0)
                need(delta.max()<2e-13,'prediction drift')
                rows.append(dict(language=r['source']['language'],peak=delta.tolist()))
                print(mode,i+1,float(delta.max()),flush=True)
            metrics[mode]=dict(issued=21504*len(rows),means=193*len(rows)*4,
                                maximum=max(max(r['peak']) for r in rows),rows=rows)
    write(output,dict(arms=NAMES,panels=metrics,cpu=process_time()-cpu,elapsed=monotonic()-start))


if __name__=='__main__':
    run(*map(Path,sys.argv[1:]))
