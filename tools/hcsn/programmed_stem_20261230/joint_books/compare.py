"""Frozen middle-window, cross-work transfer. Never look up an answer using its source ID."""
from pathlib import Path
import json,sys,argparse
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from control import check,digest,read,np
import acquire
import smooth
from radix import direct
from sparse_read import restore
from story import sizes,array_digest,pack,corpus_loader,REF

def segment(data,c):
    start=(len(data)-32769)//2
    a=np.frombuffer(data[start:start+32769],dtype='u1')
    x=a[:-1].reshape(-1,64)
    y=a[1:].astype('i8')
    n=sizes(x)
    key,hidden=c.decode(x)
    ref,prev=c.original.contexts(x)
    check(np.array_equal(key,ref) and np.array_equal(direct(x),key),'histories')
    return (key,y,n),dict(offset=start,targets=len(y),source=digest(a.tobytes()),
                          histories=digest(key.tobytes()),bounded=hidden,sty1=prev)

def old(c,source,dependency):
    lib=corpus_loader(dependency)
    chapters,_=lib.load_book(source,REF['source'])
    batches=list(lib.evaluation_batches(chapters,lib.SPLITS['test'],8,64))
    (x,y,n,key),rec=pack(c.original,batches)
    widths=sorted(set(x0.shape[1] for x0,y0 in batches),reverse=True)
    bounded=np.hstack([c.decode(np.vstack([x0 for x0,_ in batches if x0.shape[1]==t]))[0] for t in widths])
    check(np.array_equal(key['clock'],bounded),'old clock')
    return (bounded,y,n),dict(targets=len(y),stream=array_digest(x,y,n))

def test(item,c,banks):
    data,window=item
    rows={s:smooth.evaluate(data,c,b) for s,b in banks.items()}
    hands=smooth.no_samples(data,c)
    means={arm:{m:float(np.mean([v['scores'][arm][m] for v in rows.values()]))
                for m in ('accuracy','brier','nll')} for arm in rows['2941']['scores']}
    delta={s:{m:v['scores']['kn8'][m]-v['scores']['wb4'][m] for m in ('accuracy','brier','nll')}
           for s,v in rows.items()}
    return dict(window=window,scores=means,no_samples=hands,delta=delta,rows=rows)

def run(folder,fits,source,dependency,physical=None):
    pin=json.loads((D/'BOOKS.json').read_bytes())
    ref=json.loads((D.parent/'joint_story'/'RESULTS.json').read_bytes())
    _,_,c,info=read(physical)
    banks={s:smooth.produce(restore((fits/(s+'.col')).read_bytes(),v['file']),c)
           for s,v in ref['edits'].items()}
    heads={s:{k:b[k].measure for k in ('raw','kn4','kn8')} for s,b in banks.items()}
    for s,b in banks.items():
        check(heads[s]['raw']['file']==ref['edits'][s]['file'],'fit')
    books={}
    for i in acquire.IDS:
        name=str(i)
        data=(folder/(name+'.txt')).read_bytes()
        body=acquire.book(data)
        check(digest(data)==pin[name]['file'] and digest(body)==pin[name]['book'],'version')
        books[name]=test(segment(body,c),c,banks)
        print('scored',name,file=sys.stderr,flush=True)
    previous=test(old(c,source,dependency),c,banks)
    for s,v in previous['rows'].items():
        for name,orig in [('wb8','d8'),('wb4','d4')]:
            check(v['scores'][name]==ref['scores']['test']['runs'][s]['scores'][orig],'same chapter')
        # Construction of the matched bigram table by exact integer totals
        # can change tiny rounding errors versus repeated in-place additions.
        for k in ('nll','brier','accuracy'):
            check(abs(v['scores']['bigram'][k]-ref['scores']['test']['runs'][s]['scores']['bigram'][k])<1e-11,'control')
    passed=all(v['scores']['kn8']['brier']<v['scores']['wb4']['brier'] for v in books.values())
    return dict(books=books,head=heads,control=info,all_six=passed,within_book=previous)

if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__)
    for k in ('folder','fits','source','dependency'):arg.add_argument(k,type=Path)
    arg.add_argument('--physical',type=Path)
    print(json.dumps(run(**vars(arg.parse_args())),sort_keys=True,allow_nan=False,indent=1))
