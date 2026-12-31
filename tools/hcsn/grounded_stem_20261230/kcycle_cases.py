"""Scorer-side deterministic source pairing. No readout, predicted labels or model parameters."""
import base64,json,sys
from hashlib import sha256
from pathlib import Path
HERE=Path(__file__).resolve().parent
MAX=10
MODEL='3d27fff5a036e58ecdd8817b25c5a637d6c813a1bf1448c8fdc223683d15f57c'
PACKET='947b899f694c69112716ed8c2f5d47cdddf8f0c4fe5136d478eaed608f3c398f'
CLOCK=[[94,1],[92,1],[91,0],[31,0]]

def need(x,reason='contract'):
    if not x:
        raise ValueError(reason)

def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def unique(pairs):
    obj=dict(pairs)
    need(len(obj)==len(pairs))
    return obj

def load(path):
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)

def routes():
    raw=(HERE/'kroute_packet.json').read_bytes()
    need(sha256(raw).hexdigest()==PACKET)
    obj=json.loads(raw)
    old=base64.b64decode(obj['old'])
    change=base64.b64decode(obj['patch'])
    rows={i+1:old[12*i:12*i+12] for i in range(1017)}
    for p in (0,14,28):
        rows[int.from_bytes(change[p:p+2],'little')]=change[p+2:p+14]
    def field(i,j):
        return int.from_bytes(rows[i],'little')//(1331**j)%1331
    out=[]
    for i,_ in obj['queries']:
        c=field(i,2)
        out.append([i,c,field(c,3),field(c,4)])
    need(len(set(r[0] for r in out))==26)
    return out

def prepare(ground):
    need(type(ground) is dict and set(ground)=={'image','audio'})
    def groups(key,size):
        v=ground[key]
        need(type(v) is list and len(v)==size and all(type(x) is int and 0<=x<10 for x in v))
        return [[j for j,n in enumerate(v) if n==d] for d in range(10)]
    images=groups('image',2007)
    voices=groups('audio',600)
    need(all(images) and all(len(row)==60 for row in voices))
    items=[]
    for city in routes():
        addr=city[0]
        key=2*(sum(city)%5)+1
        for i in range(10):
            for a in range(10):
                seed=['kcycle1',addr,i,a]
                def draw(values,name):
                    return values[int(digest([seed,name]),16)%len(values)]
                im=draw(images[i],'im')
                voice=draw(voices[a],'voice')
                again=draw([j for j in voices[a] if j!=voice],'repeat')
                check=(key-a)%10
                extra=draw(voices[check],'code')
                def put(group,seq):
                    items.append((digest([seed,group]),[addr,*seq],group))
                age=[0,2][int(digest(seed)[0],16)%2]
                put('same' if a==i else 'conflict',[im,voice,extra,again,age])
                if a==i:
                    for t in (3,63):
                        put('expired'+str(t),[im,voice,extra,again,t])
                    bad=draw(voices[(check+1)%10],'bad')
                    put('bad_code',[im,voice,bad,again,age])
                    put('absent_image',[-1,voice,extra,again,age])
                    put('absent_code',[im,voice,-1,again,age])
                    for neg in range(8):
                        put('outside'+str(neg),[im,-2-neg,extra,-2-(neg+1)%8,age])
    items.sort()
    need(len(items)==5980 and len({e[0] for e in items})==len(items))
    return [v[1] for v in items],[v[2] for v in items]

if __name__=='__main__':
    print(json.dumps(prepare(load(sys.argv[1]))[0],separators=(',',':')))
