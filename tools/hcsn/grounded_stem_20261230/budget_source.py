"""MultiDoGO public CSV only. Produce counts of first eligible occurrences without text or IDs."""
from pathlib import Path
import json,csv,io,re,sys,hashlib
def need(v):
    if not v:
        raise ValueError("source structure")
def cue(s):
    return re.sub(r'\s+',' ',s.lower().replace('\u2018',"'").replace('\u2019',"'")).strip()
user=re.compile(r"\b(thank(s| you)?|thx|bye|goodbye|that('s| is) (it|all)|nothing else|no more|all i need|no further|have a (good|nice|great) (day|one|night))\b",re.ASCII)
close=re.compile(r"\b(bye|goodbye|good bye|take care|have (a |an )?(nice|wonderful|good|great|lovely|pleasant|excellent|enjoyable) (day|one|trip|night|stay|evening|weekend|time|meal)|welcome|my pleasure|happy to help|glad (i|to)|thank(s| you) for|enjoy (your|the)|come back|see you)\b",re.ASCII)
ask=re.compile(r"\b(anything else|what (is|would|do|time|day)|would you|do you|can i|could you|shall i|how (many|can|may|about)|which (one|would)|let me know|is there)\b",re.ASCII)
def project(group):
    last=recent=runs=0
    history=[]
    for role,t in group:
        s=cue(t)
        if role=='customer':
            recent=int(bool(user.search(s)))
            runs+=int(last!=role)
        else:
            c=4*recent+2*int(bool(close.search(s)))+int('?' in s or bool(ask.search(s)))
            history.append((4*c+sum(runs>=k for k in [2,5,8]),runs))
        last=role
    for i,t in history:
        yield i,int(runs>t),int(runs>=t+3)

def measure(raw,origin):
    need(len(raw)==origin['size'])
    need(hashlib.sha1(('blob %d\0'%len(raw)).encode()+raw).hexdigest()==origin['blob'])
    r=csv.reader(io.StringIO(raw.decode(),newline=''),strict=True)
    need(next(r)==['conversationId','turnNumber','utteranceId','utterance','authorRole'])
    groups=[]
    seen=set()
    last=None
    for row in r:
        if not row:
            continue
        id,n,uid,t,s=row
        if last!=id:
            if len(groups)==5632:
                break
            need(id and id not in seen)
            groups.append([])
            seen.add(id)
            last=id
        need(uid and n==str(len(groups[-1])) and s in ('customer','agent'))
        groups[-1].append((s,t))
    need(len(groups)>=5120)
    known=set()
    def table(lo,hi,caps):
        out=[[[0]*3 for i in range(32)] for _ in range(4)]
        dup=0
        for turns in groups[lo:hi]:
            k=tuple(turns)
            new=k not in known
            known.add(k)
            dup+=int(not new)
            for i,x,y in project(turns):
                part=int(out[0][i][0]<caps[i])
                for j in [0,1,2,3]:
                    if (j&1 and not part) or (j&2 and not new):
                        continue
                    z=out[j][i]
                    z[0]+=1
                    z[1]+=x
                    z[2]+=y
        return out,dup
    v,_=table(0,1024,[0]*32)
    f,_=table(1024,2048,[0]*32)
    caps=[a[0]//2 for a in f[0]]
    out=[]
    for i in range(2048,len(groups),512):
        end=min(len(groups),i+512)
        b,dup=table(i,end,caps)
        out.append(dict(lo=i,hi=end,caps=caps,all=b[0],first=b[1],unique=b[2],first_unique=b[3],duplicates=dup))
        caps=[a[0] for a in b[0]]
    return dict(initial=v[0],feedback=f[0],windows=out,blob=origin['blob'])
if __name__=='__main__':
    sources=json.loads(Path(__file__).with_name('dogo_sources.json').read_bytes())
    print(json.dumps(measure(Path(sys.argv[2]).read_bytes(),sources[sys.argv[1]]),sort_keys=True))
