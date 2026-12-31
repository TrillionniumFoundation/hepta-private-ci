"""Compile 60-class integer readouts for 199 binary addresses into HIA scalar functions."""
from hcsn.leased_stem_20261230 import hia_kernel as kernel
from mass_fetch import need,sha
from clock_draw import save
import numpy as np,json,ctypes as ct
SEAL='878b165dddabad025f51e295952b6573a9d5acb3ba3b32d5f4a5bbd3445b5c7f'
FILE='9c75822d9ba744d9b27b369727a11d1c5e45b1993becbff74e62907870976417'
def lower(C,name):
    need(C.dtype==np.dtype('<i2') and C.shape==(512,60)and not C[199:].any(),'code')
    A=C.astype('i8')
    neg=np.maximum(-A,0).sum(0)
    shift=int(neg.max())
    cap=shift+int(np.maximum(A,0).sum(0).max())
    need(cap*64+59<2**63,'capacity')
    args='p:u64,q:u64,r:u64,s:u64'
    src=['fn '+name+'('+args+') -> (u64) effects(read,write,trap) entry(b0)','block b0('+args+')']
    literals={};flags={}
    def val(s,t='u64'):
        key='u'+str(len(src))
        src.append('  '+key+':'+t+' = '+s)
        return key
    def num(n):
        n=int(n)
        if n not in literals:literals[n]=val('const() {"value":%d}'%n)
        return literals[n]
    def flag(i):
        if i not in flags:
            word='pqrs'[i//50]
            z=val('bit.and('+word+','+num(1<<(i%50))+')')
            flags[i]=val('compare.gt('+z+','+num(0)+')','bool')
        return flags[i]
    best=None
    for j in range(60):
        acc=num((shift-int(neg[j]))*64+59-j)
        for i in np.flatnonzero(A[:,j]):
            v=int(A[i,j])*64
            inc=val('select('+flag(int(i))+','+num(max(0,v))+','+num(max(0,-v))+')')
            acc=val('int.add.checked('+acc+','+inc+')')
        if best is None:best=acc
        else:
            test=val('compare.gt('+acc+','+best+')','bool')
            best=val('select('+test+','+acc+','+best+')')
    src+=['  ret('+best+')','end']
    return '\n'.join(src)+'\n',shift,cap

def compiled(d,hia,models):
    f=models/'intent_1B.npz'
    need(sha(f.read_bytes())==FILE,'head')
    with np.load(f,allow_pickle=False)as archive:
        matrices={k:archive[n]for k,n in [('prior','before'),('selected','after'),('all24','complete')]}
    text='hia-asm.v1 hepta.hia.program.v8 hepta_intent\nexports('+','.join(matrices)+')\n'
    meta={}
    for key,C in matrices.items():
        part,shift,cap=lower(C,key)
        text+=part;meta[key]=[shift,cap]
    src=d/'intent.hepta';src.open('xb').write(text.encode('ascii'))
    print('intent.hepta',sha(src.read_bytes()),len(text),flush=True)
    asm,native,_=kernel._compiler(hia)
    prog=asm.assemble_program(text,source_name=src.name)
    dest=d/'intent.so'
    built=native.build_program_machine(prog.as_dict(),dest)
    need(built['ok']and built['artifact_sha256']==sha(dest.read_bytes()),'native')
    out=ct.CDLL(str(dest.resolve()))
    for key in matrices:
        fun=getattr(out,key);fun.argtypes=[ct.c_uint64]*4;fun.restype=ct.c_uint64
    return matrices,meta,out,dict(program=sha(src.read_bytes()),coefficients=meta,
      compiler={k:built[k]for k in ('target','artifact_bytes','machine_text_bytes','artifact_sha256',
      'machine_text_sha256','implementation_sha256')})
def packed(ids):
    out=[0]*4
    for x in ids:
        i=int(x)
        need(0<=i<199,'flag')
        out[i//50]|=1<<(i%50)
    return tuple(out)
def run(d,hia,models,stage):
    matrices,meta,program,rec=compiled(d,hia,models)
    def read(name,h):
        b=(stage/name).read_bytes()
        need(sha(b)==h,'seal')
        return json.loads(b)
    seal=read('mass_seal.json',SEAL)
    active=read('mass_active.json',seal['active'])
    n=len(active)
    need(n==5948,'n')
    X=np.zeros((n,199),dtype='i4')
    for i,ids in enumerate(active):
        need(ids==sorted(set(ids))and 0<=ids[0]<=ids[-1]<199,'address')
        X[i,ids]=1
    rng=np.random.default_rng(71908013223)
    identity=np.eye(199,dtype='i4')
    control=np.vstack([np.zeros((1,199),'i4'),np.ones((1,199),'i4'),identity,1-identity,
        rng.integers(0,2,(32768,199),dtype='i4')])
    A=np.vstack((X,control))
    bits=[packed(np.flatnonzero(row))for row in A]
    reports={}
    for key,C in matrices.items():
        shift,cap=meta[key]
        logits=A@C[:199].astype('i4')
        truth=np.argmax(logits,1)
        maxima=logits.max(1)
        raw=np.array([getattr(program,key)(*args) for args in bits],'i8')
        ids=59-raw%64
        diffs=int((ids!=truth).sum())
        scores=int((raw//64-shift!=maxima).sum())
        expected=seal['streams']['parent'if key=='prior'else key]
        value=sha(ids[:n].astype('u1').tobytes())
        need(diffs==scores==0 and value==expected,'cross-check')
        reports[key]=dict(scores=scores,wrong=diffs,matched=value,
          ties=int(((logits[:n]==maxima[:n,None]).sum(1)>1).sum()),
          additional=sha(raw[n:].astype('<i8').tobytes()))
    save(d,'intent_native.json',dict(source=FILE,seal=SEAL,n=n,extra=len(control),reports=reports,**rec))
