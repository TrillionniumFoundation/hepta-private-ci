"""Release aggregate scores only after a separate prediction commitment."""
import hashlib,json,os,sys,re
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from pilot_project import init,order,load_index,payloads,panels,leakage,sha,need,HOPS,COUNT,verified,dump
from pilot_source import SPLITS,LOCK
from meta_project import lines
from meta_score import add,finish
RECEIPT='21cd43ac9616e4ce169c84d4529671b9ebe11ba1eb036d1d21c9197c2e3c4c3c'
def readpred(raw,digest,n):
    need(sha(raw)==digest)
    answers=[]
    for b in raw.splitlines():
        p=json.loads(b.decode('utf8'))
        need(type(p)is list and all(type(x)is str and x for x in p) and len(set(p))==len(p))
        answers.append(tuple(p))
    need(len(answers)==n)
    return answers
def compare(rows):
    metrics=defaultdict(Counter)
    for h,predict,gold in rows:
        for k in ('all',f'{h}-hop'):add(metrics[k],predict,gold)
    return {k:finish(m) for k,m in sorted(metrics.items())}
def score(source,pinfile,seedfile,projection,owner,predictions,pin,implementation):
    need(re.fullmatch('[0-9a-f]{64}',implementation)is not None)
    need(predictions.is_file()and not predictions.is_symlink())
    predicted=readpred(predictions.read_bytes(),pin,COUNT*3)
    raw=(owner/'receipt.json').read_bytes();need(sha(raw)==RECEIPT)
    signed=json.loads(raw)
    need(signed['plan']==LOCK and signed['code']==sha((HERE/'pilot_project.py').read_bytes()))
    seed=seedfile.read_bytes();pins=init(pinfile,seed)
    data=panels(source,pins)
    expected=payloads(data,seed)
    need(set(expected)==set(signed['files']))
    for name,b in expected.items():
        path=projection/name
        need(not path.is_symlink()and path.read_bytes()==b and sha(b)==signed['files'][name])
    check=leakage(source,pins,data)
    need((owner/'overlap.json').read_bytes()==dump(check))
    need(sha(dump(check))==signed['overlap_sealed_sha256'])
    gold={}
    for h in HOPS:
        source_bytes=verified(source,f'{h}-hop/vanilla/qa_test.txt',pins)
        bank=list(lines(source_bytes,SPLITS['test'][h-1]))
        for j,i in enumerate(load_index(h,'test')):
            q,left=bank[i].split('\t')
            need(data[h,'test'][j][0]==q)
            gold[h,j]=set(left.split('|'))
    counts=compare((h,p,gold[h,j])for (h,j),p in zip(order(seed,'test'),predicted,strict=True))
    need(all(counts[f'{h}-hop']['n']==COUNT for h in HOPS))
    return dict(input_sha256=signed['files']['test.npz'],receipt=RECEIPT,
                scores=counts,overlap=check,program_sha256_as_declared=implementation,
                scoring_sha256=sha(Path(__file__).read_bytes()),predictions_sha256=pin)
def synthetic():
    raw=b'["Y","X"]\n[]\n["Z"]\n'
    a=readpred(raw,sha(raw),3)
    counts=compare([(1,a[0],{'X','Y'}),(2,a[1],{'Y'}),(3,a[2],{'Z','W'})])
    c=counts['all']
    need(c['n']==3 and c['top1']==2 and c['exact_set']==1 and c['empty']==1)
    need(abs(c['macro_f1']-5/9)<1e-12 and c['micro_f1']==.75)
    rejected=0
    for b,d,n in [(raw,sha(raw),2),(raw,sha(b''),3),(b'["X","X"]',sha(b'["X","X"]'),1)]:
        try:readpred(b,d,n)
        except ValueError:rejected+=1
    need(rejected==3)
    return dict(controlled=True,denied=rejected)
if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:]==['--synthetic-only']:result=synthetic()
    else:
        need(len(sys.argv)==9)
        result=score(*map(Path,sys.argv[1:7]),*sys.argv[7:])
    print(json.dumps(result,sort_keys=True,indent=2))
