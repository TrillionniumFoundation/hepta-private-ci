"""Check integer route equivalence at the numerical boundary, zero authority."""
import ctypes as ct
import hashlib,itertools,json,struct,sys,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
Q=2**24
M=(Q+24)//25
IN=struct.Struct('<8Q')
OUT=struct.Struct('<4Q')


def sha(x):return hashlib.sha256(x).hexdigest()


def require(x,msg):
    if not x:raise ValueError(msg)


def trunc(x):return abs(x)//Q*(1 if x>=0 else -1)


def native_style(dots,mask):
    raw=[trunc(z) for z in dots]
    require(all(abs(a)<=4*Q for a in raw) and 0<=mask<=15,'outside fixed domain')
    legal=[raw[i] for i in range(4) if mask>>i&1]
    v=max(0,min(Q,max(legal,default=0)))
    u=Q-v
    routed=[trunc(x) if mask>>i&1 else trunc(x-4*Q*Q) for i,x in enumerate(dots)]
    require(all(abs(a)<=8*Q for a in routed),'range')
    win=max(range(4),key=routed.__getitem__)
    margin=min(routed[win]-routed[j] for j in range(4) if j!=win)
    offer=win if u<=Q-M and margin>=M else 4
    return dict(raw_q24=raw,routed_q24=routed,v_q24=v,u_q24=u,selected=offer)


def baseline(raw,mask):
    candidates=[(s,i) for i,s in enumerate(raw) if mask>>i&1]
    ranked=sorted(candidates+[(0,4),(0,4)],reverse=True)
    gap=ranked[0][0]-ranked[1][0]
    v=min(Q,ranked[0][0])
    return v,Q-v,gap,ranked[0][1] if gap>=M else 4


class Route:
    def __init__(self,directory):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src=(ROOT/'route.hepta').read_bytes()
        path=Path(directory)/'route.so'
        result=build_core(assemble_program(src),path,backend='native',kind='shared',
                          foreign_buffer_exports=(('route_check',64),))
        require(result['ok'] and result['artifact_sha256']==sha(path.read_bytes()),'executable')
        self.meta={k:result[k] for k in ('core_sha256','artifact_sha256','artifact_bytes','object_sha256','implementation_sha256')}
        self.meta.update(source_sha256=sha(src))
        self.lib=ct.CDLL(str(path.resolve()))
        self.call=self.lib.route_check
        self.call.argtypes=ct.c_void_p,ct.c_uint64,ct.c_void_p,ct.c_uint64
        self.call.restype=ct.c_uint64
        self.out=ct.create_string_buffer(32)

    def check(self,dots,mask):
        row=native_style(dots,mask)
        raw=row['raw_q24']
        x=IN.pack(*(a+4*Q for a in raw),*((mask>>j)&1 for j in range(4)))
        code=self.call(x,64,self.out,32)
        got=OUT.unpack(self.out.raw)
        require(code==0 and got==baseline(raw,mask),'integer rule')
        require((got[0],got[1],got[3])==(row['v_q24'],row['u_q24'],row['selected']),'route')
        if got[3]!=4:require((mask>>got[3])&1,'illegal')
        return row

    def rejects(self):
        base=[4*Q]*4+[1]*4
        bad=[]
        for i in range(8):
            for z in ((8*Q+1,2**64-1) if i<4 else (2,2**64-1)):
                t=base.copy()
                t[i]=z
                bad.append((IN.pack(*t),32))
        x=IN.pack(*base)
        bad.extend([(x[:-1],32),(x+b'0',32),(x,31),(x,33)])
        for x,n in bad:
            dst=ct.create_string_buffer(b'X'*40,40)
            require(self.call(x,len(x),dst,n)!=0 and dst.raw==b'X'*40,'reject without writing')
        return len(bad)


def exercise(route):
    scores=(-4*Q,-1,0,M-1,M,M+1,2*M-1,2*M,2*M+1,Q-1,Q,Q+1,4*Q)
    report=dict(native=route.meta,margin=M,axis=list(scores),invalid=route.rejects(),
                tests=0,abstentions=0,raw_policy_changes=0,remainder_cases=0,authority='DENY_ALL')
    h=hashlib.sha256()
    for raw in itertools.product(scores,repeat=4):
        for mask in range(16):
            dots=[z*Q for z in raw]
            row=route.check(dots,mask)
            chosen=row['selected']
            order=sorted((x,i) for i,x in enumerate(raw) if (mask>>i)&1)
            naive=order[-1][1] if order and (len(order)==1 or order[-1][0]-order[-2][0]>=M) else 4
            report['raw_policy_changes']+=naive!=chosen
            report['abstentions']+=chosen==4
            report['tests']+=1
            h.update(bytes([chosen]))
    for a,b in itertools.product((-4*Q,-1,0,M-1,M,M+1,4*Q),repeat=2):
        for sign in (-1,1):
            for mask in range(16):
                dots=[k*Q+(Q-1)*(1 if k>0 else -1 if k<0 else sign) for k in [a,b,0,-1]]
                route.check(dots,mask)
                report['remainder_cases']+=1
    report['action_stream_sha256']=h.hexdigest()
    return report


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:result=exercise(Route(td))
    raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
    f=ROOT/'BOUNDARY.json'
    if sys.argv[1:]==['--record']:
        with f.open('xb') as dest:dest.write(raw)
    require(f.read_bytes()==raw,'replay')
    print(result)
