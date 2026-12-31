"""Freeze candidate families before viewing a further 100 synthetic combinations."""
import json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from art_probe import probe
from art_diag import sha,check
CANDIDATES=(7,71,327,583)
SOURCES=['art_voice.py','art_diag.py','art_probe.py','art_select.py']
def freeze(folder):
    record=dict(sources={n:sha((HERE/n).read_bytes())for n in SOURCES},
           candidates=CANDIDATES,trial='D0 new selection; D1 new confirmation; first 100 exploratory',
           score='max min (4*full+2*action+letters) over both readouts and both timings, then sum, then fewest bits and smallest mask',
           main='natural timing; equal clocks secondary')
    body=(json.dumps(record,sort_keys=True,indent=2)+'\n').encode()
    with (folder/'art_freeze.json').open('xb')as stream:stream.write(body)
    return sha(body)
def checkseal(folder):
    f=json.loads((folder/'art_freeze.json').read_bytes())
    check(f['candidates']==list(CANDIDATES),'families')
    for n in SOURCES:check(f['sources'][n]==sha((HERE/n).read_bytes()),'freeze')
def choose(rec):
    def score(m):
        v=[]
        for n in (m,m+16):
            for mode in ('hdiff','ediff'):
                row=rec[n][mode]
                v.append(4*row['full']+2*row['action']+row['slots'][3])
        return min(v),sum(v),-m.bit_count(),-m
    return max(CANDIDATES,key=score),{i:score(i)for i in CANDIDATES}
def a1(base,folder):
    checkseal(folder)
    masks=[-1,16]+[m+i for m in CANDIDATES for i in (0,16)]
    rec=probe(base,1,masks,folder)
    best,scores=choose(rec)
    record=dict(best=best,scores=scores,results=rec)
    b=(json.dumps(record,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    with (folder/'art_selected.json').open('xb')as f:f.write(b)
    return best,scores,sha(b)
def a2(base,folder):
    checkseal(folder)
    record=json.loads((folder/'art_selected.json').read_bytes())
    m,score=choose({int(k):v for k,v in record['results'].items()})
    check(m==record['best'],'selection')
    return probe(base,2,[-1,16,m,m+16],folder)
if __name__=='__main__':
    base=Path(sys.argv[1]);folder=Path(sys.argv[2])
    folder.mkdir(parents=True,exist_ok=True)
    print(freeze(folder))
    print(a1(base,folder))
