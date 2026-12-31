"""16-state physical vote counter. No task name, DOM or page metadata."""
from pathlib import Path
from copy import copy
import sys,os,json
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from feedback_bank import a,c,r,h,need
import feedback_bank as z
import joinrun_bank as j
from compose_cell import compile_ops,SOURCE
from meta_physical import VM
import hia_draft as d

I=list(range(16))
T=[1,2,3,4,0,6,7,8,9,10,11,5,13,14,12,15]

def decoder():
    # Counts 0 to 32. Each valid residue triple occurs once in that range.
    args=list(map(d._typed,('a','b','c')))
    g=d._Builder('d')
    k,add=g.k,g.add
    mul=lambda x,y:g.emit('int.mul.checked',x,y)
    rem=lambda x,y:g.emit('int.rem.checked',x,y)
    sub=lambda x,y:g.emit('int.sub.checked',x,y)
    diff=sub(add('b',k(7)),'a')
    n=add('a',mul(k(5),rem(mul(k(3),diff),k(7))))
    valid=g.all(g.range_ok('a',4),g.range_ok('b',6),g.range_ok('c',2),
                g.range_ok(n,32),g.eq(rem(n,k(3)),'c'))
    entry=dict(id='entry',params=args,ops=g.ops,term={'op':'branch','cond':valid,
        'then':dict(target='good',args=[n]),'else':dict(target='bad',args=[])})
    ok=dict(id='good',params=[d._typed('count')],ops=[],term=dict(op='ret',values=['count']))
    bad=dict(id='bad',params=[],ops=[],term=dict(op='trap',code='bounds'))
    f=dict(name='decode',params=args,returns=['i64'],effects=['trap'],entry='entry',blocks=[entry,ok,bad])
    blob=json.dumps(dict(schema='hepta.hia.program.v9',module='vision',exports=['decode'],
                         functions=[f]),sort_keys=True,separators=(',',':')).encode()
    p=VM.verify_program(blob)
    need(p.canonical_bytes==blob,'canonical')
    log=dict(program=p.sha256,steps=0,good=0,denied=0)
    def vm(v):
        try:
            x=VM.execute_program(p,'decode',v,max_steps=130)
        except Exception as exc:
            need(getattr(exc,'code',None)=='bounds','unexpected trap')
            log['denied']+=1
            return None
        need(x['status']=='returned' and x['word_bits']==64 and x['program_sha256']==p.sha256,'decode')
        log['steps']+=x['steps']
        log['good']+=1
        return x['values'][0]
    return vm,log

def rows_for(m,b,groups):
    reward,_=j.select(m,groups,b['leak'])
    free=np.flatnonzero(~m.w[c.KEY].any(axis=1))
    avail=np.setdiff1d(free,np.r_[a.ROW,z.ROWS,r.ROWS,c.f.OUT,reward])
    p=m.w['input_projection.weight'][avail].astype(float)
    gaps=abs(np.vstack(groups).astype(float)@p.T).min(axis=0)
    selected=np.flatnonzero(gaps>2**-18)[:16]
    need(len(selected)==16 and b['leak']/64<2**-42,'clearance')
    return avail[selected],float(gaps[selected].min())

def read(m,rows):
    x=c.keys()
    y=h.m.dense_history(m.w,m.cfg,x[:,None])[:,0]
    p=m.w['input_projection.weight'][rows].astype(float)
    q=(y[:,rows].astype(float)-x.astype(float)@p.T)*64/r.UNIT
    v=np.rint(q)
    err=float(abs(v-q).max())
    need(err<.25 and v.min()>=0 and v.max()<=15 and not v[2:].any(),'field')
    return v[:2].astype('i8').tolist(),err

def write(m,rows,words):
    out=copy(m)
    out.w=dict(m.w)
    layer=out.w[c.KEY]=m.w[c.KEY].copy()
    layer[np.ix_(rows,c.COLS[:2])]=np.array(words,dtype='<f4').T*(c.gain(m)/np.float32(64))
    layer.flags.writeable=False
    return out

def create(verify=False):
    base,act=r.bind(Path(os.environ['HEPTA_VISION_MODEL']))
    mother,pages,groups,b=a.prepare(base)
    rows,gap=rows_for(mother,b,groups)
    child=write(mother,rows,[I,T])
    code,err=read(child,rows)
    need(code==[I,T] and a.read(child)[0]==pages,'counter')
    comp,live=compile_ops()
    decode,vm=decoder()
    log=dict(base=r.PIN,parent=mother.digest(),child=child.digest(),rows=rows.tolist(),gap=gap,error=err,
             compose=live,decoder=vm,started=0,invalid=0,returned=0)
    if verify:
        baseline=c.digest(base,groups)
        need(c.digest(child,groups)==baseline and child.actions()==act,'old queries')
        original=write(child,rows,[[0]*16,[0]*16])
        need(original.digest()==mother.digest(),'inverse')
        log.update(inverse=original.digest(),protected=baseline,requests=sum(map(len,groups)),
                   changed=int(np.count_nonzero(child.w[c.KEY].view('<u4')!=mother.w[c.KEY].view('<u4'))))
    def predict(bits):
        log['started']+=1
        if type(bits) is not list or len(bits)!=32 or not all(type(x) is int and x in (0,1) for x in bits):
            log['invalid']+=1
            return None
        state=I[:]
        for bit in bits:state=comp(state,code[bit])
        result=decode([state[0],state[5]-5,state[12]-12])
        log['returned']+=int(result is not None)
        return result
    SOURCE.check()
    return predict,log

def build():
    return create(False)

def check():
    import itertools
    pred,log=create(True)
    for t in range(33):
        bits=[int((i*13+17)%32<t) for i in range(32)]
        need(pred(bits)==t,'vote')
    for bad in (None,[0]*31,[1]*33,[0]*31+[True],[2]*32):
        need(pred(bad) is None,'invalid')
    vm,ctrl=decoder()
    for i,j,k in itertools.product(range(5),range(7),range(3)):
        hits=[x for x in range(33) if (x%5,x%7,x%3)==(i,j,k)]
        need(vm([i,j,k])==(hits[0] if hits else None),'decoder')
    SOURCE.check()
    return dict(live=log,control=ctrl)

if __name__=='__main__':
    print(json.dumps(check(),sort_keys=True,separators=(',',':')))
