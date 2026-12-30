"""Coarse, entity-blind event drives and two independent implementations of the HCSN/theta readout."""
import os,sys,json,zlib,base64,hashlib,tempfile,itertools
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
D=Path(__file__).resolve().parent
OLD=D.parent/'fact_retention'
sys.path[:0]=[str(OLD),str(D.parent)]
import stream as S
from stem import advance
from hia_theta import ThetaMemory,positive_grid
from stem_capacity.bank import step
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
for k,h in json.loads((OLD/'MANIFEST.json').read_bytes()).items():assert sha((OLD/k).read_bytes())==h
def write(path,x):
    data=pack(x)+b'\n'
    if path.exists():assert path.read_bytes()==data,path.name
    else:path.write_bytes(data)
def js(path):return json.loads(path.read_bytes())
def baseline(root):
    # Existing two-event HCSN head, physically recomputed from its sealed binary32 weights.
    from cell import parent,read,active
    data=parent(root)
    m,y=read(data)
    assert all(active(m,a)==S.source(a%16,a//16) for a in range(2048))
    return np.array([2*active(m,a)-1 for a in range(2048)],np.int64)
def support(c,t):
    p,d=c[t]
    return tuple(e[1] for e in d['winner']) if p['agree'] else ()
def old_hints(c):
    # Equality of already emitted candidates is a boolean, never an entity key.
    p,h=c['bound']
    r=support(c,'bound')
    flags=[len(r)>2,len(r)==4,h['groups']>h['winning'],h['winning']>1,h['eligible']>h['terminals'],h['eligible']>2,
           c['atoms'][0]['agree']==p['agree'],c['mixed'][0]['agree']==p['agree'],len(set(r))<len(r),
           r[0] in GEO,r[-1] in GEO,r[0] in NATION or r[-1] in NATION,
           bool(set(r)&OFFICE),bool(set(r)&PARENT),bool(set(r)&MAKER)]
    return sum(int(v)<<j for j,v in enumerate(flags))
GEO={131,159,19,20,276,740,36}
NATION={17,27,495,1376}
OFFICE={6,35,1037,1308}
PARENT={22,25}
MAKER={178,176,170,112,127}
FAMILIES=((17,27,495,1376),(131,159,276,740),(19,20),(36,30,47),(37,364,1412,103,407,282),
          (22,25,26,40,3373),(140,69,108,101,106),(6,35,1037,1308,488,169,39),
          (112,170,178,176,127),(641,413,118,286,54),(136,50,449,175,86,57),(38,1303),
          (131,159,17,19,20,276,740,36),(27,19,20,26,22,25,40,3373,69,103,106),
          (6,35,36,37,38,30),(136,170,50,449,175,86,57,641,118,54))
C=len(FAMILIES)+4
DT=.35
SCALE=1<<20
ARMS=('parent','old15','mean','ordered','states','theta','field')
def events(c):
    path=support(c,'bound')
    side=[support(c,t) for t in ('atoms','mixed')]
    history=[]
    for t,r in enumerate(path):
        flags=[r in band for band in FAMILIES]
        flags+=[r in path[:t],r in path[t+1:]]
        flags+=[t<len(v) and v[t]==r for v in side]
        history.append(sum(int(v)<<j for j,v in enumerate(flags)))
    return tuple(history)
def public(root,tag):
    rows,total=S.groups(root,tag)
    observations=json.loads((root/'mq_world_blind'/(tag+'_answers.json')).read_bytes())
    x=json.loads((root/'mq_features'/(tag+'_input.json')).read_bytes())
    z=[(i+16*j,old_hints(c),events(c)) for it,c in zip(x,observations,strict=True) if it for i,j in (it,)]
    assert [(a,len(h)) for a,q,h in z]==[x for row in rows for x in row]
    return z,rows,total
def feedback(root,tag,rows):
    file=root/'feedback_logs'/(tag+'_ledger.json')
    log=json.loads(S.checked(file,S.IDS[tag]))
    assert [[a for a,d in r] for r in rows]==[[i+16*j for i,j,y in r] for r in log]
    return np.array([2*y-1 for row in log for i,j,y in row],np.int64)
def signed(x,width):
    return (((np.asarray(x,dtype='i8')[...,None]>>np.arange(width))&1)*2-1).astype(float)
def direct_basis(depth):
    # Direct algebraic control. Tabulate all one-channel histories, never examples or path identities.
    drives=signed(np.arange(1<<depth),depth)
    a=np.ones(len(drives))
    b=np.full_like(a,.375)
    rates,mass,_=positive_grid()
    response=np.zeros_like(b)
    for t,h in enumerate(drives.T):
        b,a=step(h,DT,b,a)
        coeff=mass@(-np.expm1(-rates*DT)*np.exp(-rates*DT*(depth-1-t)))
        response+=coeff*b
    return np.stack((4*(b-.375),2*(.75-a),4*(response-.375)),axis=1)
def lookup(table,H):
    encoded=np.sum((H>0)*(1<<np.arange(H.shape[1]))[None,:,None],axis=1)
    return table[encoded].transpose(0,2,1)
def physical(z):
    stats=Counter()
    bank=np.zeros((len(z),3,C),float)
    match=np.zeros_like(bank)
    ordered=np.zeros((len(z),4,C),float)
    for d in (2,3,4):
        pos=[i for i,(a,w,row) in enumerate(z) if len(row)==d]
        if not pos:continue
        H=signed([z[i][2] for i in pos],C)
        ordered[pos,:d]=H
        # Every path starts from the same physical state. Neither prior questions nor replies set the clock.
        b=np.full((len(H),C),.375)
        a=np.ones_like(b)
        mem=ThetaMemory(backend='hia')
        for x in H.transpose(1,0,2):
            b,a=advance(x,b,a,DT)
            theta=mem.step(b,DT)
        actual=np.stack((4*(b-.375),2*(.75-a),4*(theta-.375)),axis=1)
        theory=lookup(direct_basis(d),H)
        assert np.max(abs(actual[:,:2]-theory[:,:2]))<1e-12
        err=float(np.max(abs(actual[:,2]-theory[:,2])))
        assert err<=4*mem.error_bound+1e-12
        stats['HIA_Q24_calls']+=mem.native_calls
        stats['max_theta_diff']=max(stats['max_theta_diff'],err)
        stats['theta_diff_bound']=max(stats['theta_diff_bound'],4*mem.error_bound+1e-12)
        bank[pos]=actual
        match[pos]=theory
    return bank,match,ordered,dict(stats)
def inputs(z,bank,ordered):
    ident=signed([w for a,w,h in z],15)
    depth=np.array([len(h) for a,w,h in z],float)
    views=dict(parent=None,old15=None,mean=ordered.sum(axis=1)/depth[:,None],ordered=ordered.reshape(len(z),-1),
               states=bank[:,:2].reshape(len(z),-1),theta=bank[:,2],field=bank.reshape(len(z),-1))
    result={}
    for name,y in views.items():
        result[name]=np.column_stack([np.ones(len(z)),ident]+([] if y is None else [y]))
        assert abs(result[name]).max()<=2.5
    return result
def prepare(root,tag):
    os.environ['HEPTA_REPO_ROOT']=str(root)
    tempfile.tempdir=str(D)
    signs=baseline(root)
    z,rows,total=public(root,tag)
    b,f,h,stats=physical(z)
    direct=inputs(z,f,h)
    pulse=inputs(z,b,h)
    stats.update(visible=sha(pack(z)),eligible=len(z),groups=len(rows),total=total)
    return z,rows,signs,pulse,direct,stats
