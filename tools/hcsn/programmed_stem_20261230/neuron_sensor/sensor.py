"""Feature-only UCI preprocessor. Never consumes class columns or any user context."""
from pathlib import Path
import ast,hashlib,math,json,struct
from functools import lru_cache
from bisect import bisect_left
ROOT=Path(__file__).resolve().parent
PEN='pendigits'
OPT='optdigits'
SOURCES={PEN:(3498,16,100,'8bd03229c5c5291fefe43e45465dd948d2645bf23328b9d993e0b777666b2015'),
         OPT:(1797,64,16,'6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8')}
STROKE_SHA='733767c63eb9a0ac8db1eebf4396cae1e3a4d8772417b251e69cb39e58a7425d'


def need(ok):
    if not ok:
        raise ValueError('sensor contract')


def h(raw):
    return hashlib.sha256(raw).hexdigest()


def raw_lines(source,home):
    n,_,_,sha=SOURCES[source]
    raw=(Path(home)/(source+'.tes')).read_bytes()
    need(h(raw)==sha and len(raw.splitlines())==n)
    return raw.splitlines()


def features(source,home):
    _,width,cap,_=SOURCES[source]
    rows=[]
    for line in raw_lines(source,home):
        fields=line.rsplit(b',',1)[0].split(b',')
        need(len(fields)==width)
        row=bytes(int(v) for v in fields)
        need(max(row)<=cap)
        rows.append(row)
    return rows


def streams(source,rows):
    # Ordering deliberately depends only on the public source name and row index.
    rank=sorted(range(len(rows)),key=lambda i:h(f'hepta.sensor.readout.v1|{source}|{i}'.encode()))
    seen=set()
    unique=[]
    for i in rank:
        if rows[i] not in seen:
            unique.append(i)
            seen.add(rows[i])
    need(len(unique)>=774)
    return [unique[i:i+258] for i in range(0,774,258)],len(seen)


@lru_cache(None)
def strokes():
    raw=(ROOT.parent/'pen_cell.py').read_bytes()
    need(h(raw)==STROKE_SHA)
    statements=ast.parse(raw).body
    item,=[s.value for s in statements if isinstance(s,ast.Assign) and getattr(s.targets[0],'id',None)=='STROKES']
    return ast.literal_eval(item)


def arcs(p):
    a=[0.]
    for u,v in zip(p,p[1:]):
        a.append(a[-1]+math.dist(u,v))
    return a


def sample(p,n,speed):
    a=arcs(p)
    q=[]
    for i in range(n):
        t=a[-1]*(i/(n-1))**speed
        j=min(len(a)-1,max(1,bisect_left(a,t)))
        z=(t-a[j-1])/(a[j]-a[j-1])
        q.append(tuple((1-z)*u+z*v for u,v in zip(p[j-1],p[j])))
    return q


def norm(p,w,hgt):
    low=[min(v) for v in zip(*p)]
    span=[max(v)-m for v,m in zip(zip(*p),low)]
    return [(w*(x-low[0])/span[0],hgt*(y-low[1])/span[1]) for x,y in p]


def pen(p):
    for skew in (-.23,0.,.23):
        for pace in (.83,1.15):
            coords=sample([(x+skew*y,y) for x,y in p],8,pace)
            if len({round(x,6) for x,y in coords})<2:
                continue
            yield tuple(round(z) for xy in norm(coords,100,100) for z in xy)


def optical(p,digit):
    for w in ((1.1,2.8) if digit==1 else (3.,4.6)):
        for skew in (-.17,0.,.17):
            curve=sample(norm(p,w,6.6),96,1.)
            mx=sum(x for x,y in curve)/96
            my=sum(y for x,y in curve)/96
            ink=set()
            for a,b in curve:
                x,y=4+a-mx+skew*(b-my),4+my-b
                for u in range(max(0,int(4*x)-3),min(32,int(4*x)+4)):
                    for v in range(max(0,int(4*y)-3),min(32,int(4*y)+4)):
                        if ((u+.5)/4-x)**2+((v+.5)/4-y)**2 <= .675**2:
                            ink.add((u,v))
            raster=[0]*64
            for u,v in ink:
                raster[8*(v//4)+u//4]+=1
            yield tuple(raster)


@lru_cache(None)
def bank(source):
    library=[]
    for k,paths in enumerate(strokes()):
        proto=set()
        for text in paths:
            points=[tuple(map(int,token)) for token in text.split()]
            if source==PEN:
                if k in (0,8):
                    free=points[:-1]
                    for j in range(0,len(free),2):
                        loop=free[j:]+free[:j]+[free[j]]
                        proto.update(pen(loop))
                        proto.update(pen(loop[::-1]))
                else:
                    proto.update(pen(points))
            else:
                proto.update(optical(points,k))
        need(proto)
        library.append(sorted(proto))
    return library


@lru_cache(None)
def order(source):
    if source==PEN:
        return tuple(tuple(range(2*j,2*j+2)) for j in range(8))
    return tuple(tuple(i for i in range(64) if (3*(i%8)+5*(i//8))%8==j) for j in range(8))


def channels(scores):
    winner=min(range(10),key=lambda i:scores[i])
    bits=[]
    for k in range(4):
        a=scores[winner]
        b=min(d for i,d in enumerate(scores) if (i^winner)&(1<<k))
        magnitude=900+100*(b-a)//(a+b+1)
        bits.append(magnitude if winner&(1<<k) else -magnitude)
    return tuple(bits)


def observe(source,row,detail=False):
    distances=[[0]*len(table) for table in bank(source)]
    output=[]
    for indices in order(source):
        for group,state in zip(bank(source),distances,strict=True):
            for k,template in enumerate(group):
                loss=0
                for i in indices:
                    gap=row[i]-template[i]
                    loss+=gap*gap
                state[k]+=loss
        scores=[min(z) for z in distances]
        code=channels(scores)
        output.append((scores,code) if detail else code)
    return output


def token(codes):
    return b''.join(struct.pack('<4h',*p) for p in codes)


def bank_digest(source):
    return h(json.dumps(bank(source),separators=(',',':')).encode())


def split(source,rows,orders):
    listing,unique=streams(source,rows)
    records=[]
    for ids in listing:
        codes=[orders[ids[0]][-1]]
        for i in ids[1:257]:
            codes.extend(orders[i])
        codes.append(orders[ids[257]][0])
        need(len(codes)==2050)
        records.append(token(codes))
    return records,listing,unique
