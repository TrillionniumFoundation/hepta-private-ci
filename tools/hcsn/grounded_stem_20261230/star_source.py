"""Read a fixed public STAR archive in memory. Release only aggregate event counts."""
import hashlib,json,sys
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parent))
from budget_source import project,need,cue
import re
finished=re.compile(r"\b(booked|scheduled|confirmed|reserved|processed|submitted|successfully|completed|placed|reference|confirmation|ticket number|tracking number|order number|reservation number|receipt|sent you|was sent|all set|taken care of|approved|resolved|cancelled|canceled|done|have a (good|nice|great)|you're welcome|you are welcome)\b",re.ASCII)
def refine(turns):
    agents=(cue(s) for role,s in turns if role=='agent')
    for (i,x,y),s in zip(project(turns),agents,strict=True):
        # Conditional split within a pre-existing cue, known before any later turns.
        child=int('?' in s) if (i//4)&1 else int(bool(finished.search(s)))
        yield 2*i+child,x,y

REF='3058975092cdd09798e4a3a9e4ae135755824545'
PIN='e7aff0d7569d171fc6916c5ce79a0309077790b92908500ecd01a7fdd502799c'
def sortkey(path):
    return hashlib.sha256(('hcsn-star-progress-v1\t'+path+'\n').encode()).digest(),path

def load(data):
    need(len(data)<=128*1024*1024)
    base='STAR-'+REF+'/'
    names=['dialogues/%d.json'%k for k in range(1,6653)]
    with ZipFile(BytesIO(data)) as z:
        rows=[x for x in z.infolist() if x.filename.startswith(base+'dialogues/') and not x.is_dir()]
        need(len(rows)==6652 and set(x.filename for x in rows)=={base+k for k in names})
        need(sum(x.file_size for x in rows)==94558657)
        listing=hashlib.sha256()
        for path in names:
            b=z.read(base+path)
            git=hashlib.sha1(('blob %d\0'%len(b)).encode()+b).hexdigest()
            listing.update(('%s\t%s\t%d\n'%(path,git,len(b))).encode())
        need(listing.hexdigest()==PIN)
        ordered=sorted(names,key=sortkey)
        for name in ordered:
            d=json.loads(z.read(base+name))
            turns=[]
            for e in d['Events']:
                if e['Action']!='utter' or e['Agent'] not in ('User','Wizard'):
                    continue
                need(type(e['Text']) is str)
                turns.append(('agent' if e['Agent']=='Wizard' else 'customer',e['Text']))
            yield tuple(turns)

def blank():
    return [[[0]*3 for _ in range(64)] for _ in range(4)]

def summarize(records):
    known=set()
    records=iter(records)
    def window(lo,hi,caps):
        counts=blank()
        dup=0
        missing=[0,0]
        groups=[]
        for j in range(lo,hi):
            t=next(records)
            duplicate=t in known
            known.add(t)
            dup+=duplicate
            for k,role in enumerate(['customer','agent']):
                missing[k]+=int(not any(s==role for s,_ in t))
            if lo==5632 and (j-lo)%30==0:
                groups.append(blank())
            for i,x,y in refine(t):
                use=counts[0][i&~1][0]+counts[0][i|1][0]<caps[i>>1]
                for a in range(4):
                    if (a&2 and duplicate) or (a&1 and not use):
                        continue
                    for batch in [counts]+groups[-1:]:
                        v=batch[a][i]
                        v[0]+=1
                        v[1]+=x
                        v[2]+=y
        return dict(lo=lo,hi=hi,all=counts[0],first=counts[1],unique=counts[2],
                    first_unique=counts[3],caps=caps,duplicates=dup,missing=missing),groups
    first,_=window(0,1024,[0]*32)
    second,_=window(1024,2048,[0]*32)
    quota=lambda t:[t[i][0]+t[i+1][0] for i in range(0,64,2)]
    caps=[n//2 for n in quota(second['all'])]
    windows=[]
    for i in range(2048,5633,512):
        record,groups=window(i,6652 if i==5632 else i+512,caps)
        windows.append(record)
        caps=quota(record['all'])
    need(len(groups)==34 and next(records,None) is None)
    return dict(pin=PIN,initial=first['all'],feedback=second['all'],windows=windows,
                prefix=[[v['duplicates'],v['missing']] for v in [first,second]],blocks=groups)

if __name__=='__main__':
    print(json.dumps(summarize(load(Path(sys.argv[1]).read_bytes())),sort_keys=True,separators=(',',':')))
