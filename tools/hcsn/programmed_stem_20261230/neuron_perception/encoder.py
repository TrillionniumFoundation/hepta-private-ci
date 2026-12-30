"""Generate exact HMCELL3 matrices from hand-written strokes only. No UCI rows used."""
import hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/'neuron_sensor'
sys.path.insert(0,str(OLD))
import reader as prior
import sensor as S
from calendar_form.contract import require,envelope,canonical
Q=4096
GROUPS=(12,35,18,18,24,18,18,24,24,24)
MODES=('identity','smooth','contour','blocks')


def dual(template,mode):
    out=[]
    for i,t in enumerate(template):
        y,x=divmod(i,8)
        near=[template[8*b+a] for a,b in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)) if 0<=a<8 and 0<=b<8]
        if mode=='identity':
            d=t
        elif mode=='blocks':
            d=sum(template[i^z] for z in (0,1,8,9))
        elif mode=='smooth':
            d=5*t+sum(near)
        else:
            require(mode=='contour')
            d=5*t-sum(near)
        out.append(d)
    return out


def linear(name,columns):
    # Output column includes the final bias coefficient.
    inputs=len(columns[0])-1
    out=len(columns)
    require(0<inputs<=512 and 0<out<=32 and all(len(c)==inputs+1 for c in columns))
    w=[Q*int(i==j) for i in range(inputs+1) for j in range(inputs)]
    w.extend(v for row in zip(*columns,strict=True) for v in row)
    require(max(map(abs,w))<=32767)
    blob=struct.pack('<8s4H2I',b'HMCELL3\0',1,inputs,inputs,out,Q,len(w))+struct.pack('<%dh'%len(w),*w)
    return blob,dict(name=name,shape=[inputs,inputs,out],parameters=len(w),maximum=max(map(abs,w)),digest=S.h(blob))


def weights():
    bank=S.bank(S.OPT)
    require(tuple(map(len,bank))==GROUPS)
    cells=[]
    for mode in MODES:
        columns=[]
        for templates in bank:
            for t in templates:
                d=dual(t,mode)
                c=[32*z for z in d]
                c.extend(-sum(t[i]*d[i] for i in ids) for ids in S.order(S.OPT))
                columns.append(c+[0])
        for j in range(0,len(columns),32):
            cells.append(linear(mode+'.'+str(j//32),columns[j:j+32]))
    # Integer comparison with exact radix-1024 high and low words.
    pair=[]
    for j in range(16):
        c=[0]*65
        c[4*j:4*j+4]=[1024,1,-1024,-1]
        pair.append(c)
    cells.append(linear('compare',pair))
    pairs=[(a,b) for a in range(10) for b in range(a+1,10)]
    top=[]
    for j in range(10):
        top.append([512*((a==j)-(b==j)) for a,b in pairs]+[-4096])
    cells.append(linear('all_nine_opponents',top))
    # First ten bits require unanimity. Last ten are a strict-majority control.
    vote=[]
    for bias in (-7,-5):
        for j in range(10):
            vote.append([8192*int(i%10==j) for i in range(40)]+[bias*Q])
    cells.append(linear('agreement',vote))
    out=[[-8192*int((j>>k)&1==0) for j in range(10)]+[Q] for k in range(4)]
    cells.append(linear('channel_code',out))
    require(len(cells)==32)
    bundle=b''.join(struct.pack('<I',len(b))+b for b,_ in cells)
    return bundle,[d for _,d in cells]


def lock(write=False):
    digest=prior.lock()
    require(digest=='5402cbd97070fca2f9af4dcbe6143d52654ab4731672ae5ca06d3b93e8cfe1ec')
    bundle,details=weights()
    plan=envelope(external_actions=0,inputs=S.SOURCES[S.OPT],prior=digest,
        artifacts=details,bundle=S.h(bundle),length=len(bundle),strokes=S.STROKE_SHA,
        group_sizes=GROUPS,observations='64 visible pixels, phase, cold-reset flag',
        adapter={name:S.h((ROOT/name).read_bytes()) for name in
                 ('PROTOCOL_ZH.md','encoder.py','pipeline.py','perception.rs','paths.py')})
    return prior.save('LOCK',plan,write,ROOT)
