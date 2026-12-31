"""ABCD v1.1. Frozen extractor. No second-stage record is decoded in first-stage mode."""
from pathlib import Path
from hashlib import sha1,sha256
from io import BytesIO
import gzip,json,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_source import refine,need
SOURCE=dict(repo='asappresearch/abcd',ref='6b8700ce67c6b37b062dd7a60abc76d7ef832a97',
            path='data/abcd_v1.1.json.gz',bytes=36985084,blob='c6fecb3aed30309ca3456ed93a0a19c98cade1a4')
def selected(b,stage):
    # The compressed container is shared. Scan JSON delimiters only, outside strings.
    need(stage in ('plan','test'))
    wanted={'train','dev'} if stage=='plan' else {'train','dev','test'}
    visible={}
    depth=0
    keys=set()
    token=re.compile(rb'"(?:[^"\\]++|\\.)*+"|[\[\]{}]')
    for m in token.finditer(b):
        c=b[m.start()]
        if c==34:
            if depth==1:
                key=json.loads(m[0])
                need(key in ('train','dev','test') and key not in keys)
                keys.add(key)
        elif c in (91,123):
            if depth==1:
                need(c==91 and key is not None)
                start=m.start()
            depth+=1
        else:
            depth-=1
            need(depth>=0)
            if depth==1:
                need(c==93 and key)
                if key in wanted:
                    visible[key]=json.loads(b[start:m.end()])
                key=None
    need(not depth and keys=={'train','dev','test'} and set(visible)==wanted)
    return visible

def compact(v):
    return (json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
def sortkey(obj):
    v=obj['convo_id']
    need(type(v) in (int,str) and str(v))
    return sha256(('hcsn-abcd-v1\t'+str(v)+'\n').encode()).digest()
def turns(record):
    rows=[]
    for role,text in record['original']:
        need(role in ('agent','customer','action'))
        if role!='action':
            need(type(text) is str)
            rows.append((role,text))
    return tuple(rows)

def summarize(data,stage,pin=''):
    seen=set()
    ids=set()
    def ordered(k):
        rows=sorted(data[k],key=sortkey)
        for row in rows:
            key=sortkey(row)
            need(key not in ids)
            ids.add(key)
        return rows
    def panel(rows,hi):
        result=dict(hi=hi,dialogs=len(rows),duplicates=0,full=[[0]*3 for _ in range(64)],distinct=[[0]*3 for _ in range(64)])
        for obj in rows:
            t=turns(obj)
            old=t in seen
            seen.add(t)
            result['duplicates']+=int(old)
            for i,x,y in refine(t):
                for name in (['full'] if old else ['full','distinct']):
                    v=result[name][i]
                    v[0]+=1
                    v[1]+=x
                    v[2]+=y
        return result
    raw=ordered('train')
    n=min(5632,len(raw))
    need(n>=1031)
    cuts=[0,512,1024]+[1024+(n-1024)*i//7 for i in range(1,8)]
    train=[panel(raw[l:r],r) for l,r in zip(cuts,cuts[1:])]
    # The unused suffix never contributes to training or the duplicate filter.
    dev=ordered('dev')
    m=len(dev)//2
    need(m>=1)
    obj=dict(train=train,dev=[panel(dev[:m],m),panel(dev[m:],len(dev))])
    if stage=='plan':
        return obj
    need(stage=='test' and sha256(compact(obj)).hexdigest()==pin)
    test=ordered('test')
    need(test)
    return panel(test,len(test))

def extract(raw,stage,pin=''):
    need(len(raw)==SOURCE['bytes'] and sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==SOURCE['blob'])
    with gzip.GzipFile(fileobj=BytesIO(raw)) as f:
        b=f.read(700000001)
    need(len(b)<700000001)
    return summarize(selected(b,stage),stage,pin)

if __name__=='__main__':
    sys.stdout.buffer.write(compact(extract(Path(sys.argv[1]).read_bytes(),*sys.argv[2:])))
