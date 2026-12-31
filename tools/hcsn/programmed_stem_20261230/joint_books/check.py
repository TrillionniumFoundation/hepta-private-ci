"""Independent byte-string reference. No vectorized suffix construction on the reference side."""
from pathlib import Path
from collections import Counter,defaultdict
import json,struct,sys,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from compare import acquire,REF,corpus_loader,check,smooth,np,read,restore,digest

def training(lib,chapters,s):
    row=defaultdict(Counter)
    prev=defaultdict(set)
    rng=np.random.default_rng(100000+int(s))
    for _ in range(100):
        x,y=lib.sample_batch(chapters,lib.SPLITS['train'],rng,8,64)
        for u,v in zip(x,y):
            text=bytes(list(u)+[v[-1]])
            for t in range(1,65):
                for j in range(min(t,8)+1):
                    word=text[t-j:t]
                    row[word][text[t]]+=1
                    if t>j and j<8:prev[word,text[t]].add(text[t-j-1])
    moved=defaultdict(Counter)
    for (word,col),different in prev.items():moved[word][col]=len(different)
    return row,moved

def independent(row,moved,prefix,limit):
    # Common integer denominator, no conventional division until the final probability.
    m=moved[b'']
    a=[10*m[i]+1 for i in range(256)]
    b=sum(a)
    for j in range(1,min(limit,len(prefix))+1):
        counts=(row if j==limit else moved).get(prefix[-j:])
        if not counts:continue
        a=[v*(3*len(counts)) for v in a]
        for k,num in counts.items():a[k]+=(4*num-3)*b
        b*=4*sum(counts.values())
        check(sum(a)==b,'rational')
    return [z/b for z in a]

def run(folder,fits,source,dependency):
    ref=json.loads((D/'RESULTS.json').read_bytes())
    lib=corpus_loader(dependency)
    chapters,_=lib.load_book(source,REF['source'])
    _,_,c,_=read()
    windows=[]
    pins=json.loads((D/'BOOKS.json').read_bytes())
    for i in acquire.IDS:
        raw=(folder/(str(i)+'.txt')).read_bytes()
        check(digest(raw)==pins[str(i)]['file'],'edition')
        body=acquire.book(raw)
        center=(len(body)-32769)//2
        for j in range(64):
            begin=center+64*((137*j+19)%512)
            windows.append(body[begin:begin+j+1])
    keys=np.array([[int.from_bytes(w[-d:],'big') if len(w)>=d else 0 for w in windows] for d in range(1,9)],'<u8')
    n=np.array(list(map(len,windows)))
    result={}
    for s in REF['windows']:
        row,moved=training(lib,chapters,s)
        saved=(fits/(s+'.col')).read_bytes()
        bank=smooth.produce(restore(saved,ref['head'][s]['raw']['file']),c)
        check(saved[:4]==b'COL1','field')
        cells=0
        for d,key,col,freq in struct.iter_unpack('<BQBI',saved[4:]):
            check(row[key.to_bytes(d,'big')][col]==freq,'count')
            cells+=1
        check(cells==sum(map(len,row.values())),'coverage')
        stats={}
        for limit in (4,8):
            got,_=bank['kn'+str(limit)].conditional(keys,n)
            refp=np.array([independent(row,moved,w,limit) for w in windows])
            err=np.abs(got-refp)
            check(err.max()<1e-13,'probability')
            stats[str(limit)]=dict(maximum=float(err.max()),count=got.size,
                                   argmax_differences=int(np.count_nonzero(got.argmax(1)!=refp.argmax(1))))
        result[s]=dict(nonzero_weights=cells,prefixes=len(windows),orders=stats)
    return result

if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
