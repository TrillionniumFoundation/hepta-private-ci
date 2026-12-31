"""HCSN clock-assisted relation editor. Only tokens enter the two histories."""
from pathlib import Path
import ctypes as ct
from functools import lru_cache
import hashlib,sys,json,math,struct
import numpy as np
from sheet_split import check,sha,write
import r2_assign as p
from r2_hia import Body,score,bits,real,kernel
from rq_control import Head
FIXED='0252809b5da76a8762c70ca9330b0450abaa76735fe14f5f13280ba7ba27ac16'
TARGET=(8.,-4.,4.,-2.)
def rows():
    x=np.ones((1,1),'i1')
    h,e=p.trace(x,*p.initial())
    # Match each tap's one-observation contribution on the EWMA control.
    vec={'hcsn':np.asarray(TARGET),'ewma':np.asarray(TARGET)*h[0]/e[0]}
    out={}
    for k,v in vec.items():
        raw=np.zeros(24);raw[:4]=v
        out[k]=p.m.frozen_field(np.stack([-raw/2,raw/2]))
    return out
def field():
    parent=p.fields()
    new=rows()
    result={}
    for k,v in new.items():
        base=parent['prior_'+k]
        child=base.copy();mask=base.view('<u4')!=v.view('<u4')
        child[mask]=v[mask]
        check(v.tobytes()==child.tobytes(),'write')
        result[k]=dict(parent=p.m.field_hash(base),output=p.m.field_hash(child),values=v.tolist(),
                       positions=int(mask.sum()))
        child[mask]=base[mask]
        check(p.m.field_hash(child)==p.m.field_hash(base),'undo')
    return result
def reopen(rec):
    check(rec==field(),'field metadata')
    out={k:p.m.frozen_field(np.array(v['values'],dtype='<f4'))for k,v in rec.items()}
    check(all(p.m.field_hash(v)==rec[k]['output']for k,v in out.items()),'field bytes')
    return out
def code(source,field):
    data=Path(source).read_bytes()
    check(sha(data)==FIXED,'upstream terminal')
    raw=data.decode().splitlines()
    raw[0]='hia-asm.v1 hepta.hia.program.v8 rq_terminal'
    raw[1]=raw[1][:-1]+',semantic,merge,choose)'
    txt=chr(10).join(raw)+chr(10)
    txt+=score('semantic',field[1].astype(float)-field[0].astype(float))
    u=Body('merge',2)
    txt+=u.body(u.finite(u.add(u.finite('v0'),u.finite('v1'))))
    u=Body('choose',2)
    first=u.val('compare.eq(v1,'+u.num(0)+')','bool')
    cut=u.val('select('+first+','+u.num(bits(1/8))+','+u.num(bits(7/8))+')')
    pos=u.call('positive',u.call('delta','v0',cut))
    neg=u.call('positive',u.call('delta',u.num(bits(0.)),u.add('v0',cut)))
    twice=u.val('int.mul.checked('+neg+','+u.num(2)+')')
    txt+=u.body(u.val('int.add.checked('+pos+','+twice+')'))
    return txt
def native(deps,out,asm_source):
    asm,back,_=kernel._compiler(deps)
    prog=asm.assemble_program(asm_source,source_name='rq_terminal.hepta')
    target=out/'rq_terminal.so'
    check(not target.exists(),'fresh')
    info=back.build_program_machine(prog.as_dict(),target)
    check(info['ok']and sha(target.read_bytes())==info['artifact_sha256'],'native')
    lib=ct.CDLL(str(target.resolve()))
    for name,n in dict(lane_a=4,lane_b=4,delta=2,semantic=4,choose=2,merge=2).items():
        fun=getattr(lib,name);fun.argtypes=[ct.c_uint64]*n;fun.restype=ct.c_uint64
    return lib,{k:info[k]for k in ('target','schema','core_sha256','implementation_sha256','artifact_sha256',
             'artifact_bytes','machine_text_sha256','machine_text_bytes')}
def encode(x):
    # Positive, zero and negative events use ++,+- and -- respectively.
    return tuple(1 if z>=0 else -1 for z in x),tuple(1 if z>0 else -1 for z in x)
def choose(value,role):
    cut=(1/8,7/8)[role]
    return int(value>cut)+2*int(value< -cut)
def step(lib,state,v):
    a,b=state
    y=[(i,v+1,b[i],a[i])for i in range(4)]
    return tuple(lib.lane_a(*arg)for arg in y),tuple(lib.lane_b(*arg)for arg in y)
def diff(lib,state):
    a,b=state
    return tuple(lib.delta(x[i],x[i+1])for i in (0,2)for x in (b,a))
def dot(x,w):
    y=w[1].astype(float)-w[0].astype(float)
    val=x[0]*y[0]
    for i in range(1,4):val+=x[i]*y[i]
    return float(val)
class Bank:
    def __init__(self,fields,lib=None):
        self.fields,self.lib=fields,lib
        self.par=p.initial()
        self.requests=0
        self.updates=0
        self.references=0
        self.gap=[math.inf,math.inf]
        self.hit=hashlib.sha256()
        self.answer=lru_cache(maxsize=65536)(self._one)
        self.raw=lru_cache(maxsize=65536)(self._raw)
        self.byword=lru_cache(maxsize=65536)(self._byword)
    def _byword(self,x):
        if not x:return ((bits(.5),)*4,)*2
        self.updates+=1
        return step(self.lib,self.byword(x[:-1]),x[-1])
    def _raw(self,x):
        pair=encode(x)
        h,e=p.trace(np.array(pair,'i1'),*self.par)
        expected=tuple(sum(dot(u,self.fields[k])for u in z)for k,z in [('hcsn',h),('ewma',e)])
        if self.lib is None:return expected
        result=[]
        for i,v in enumerate(pair):
            # Recursive cache never owns a terminal update. It stores prefixes only.
            state=self.byword(v) if len(v)<=200 else self.slow(v)
            vals=diff(self.lib,step(self.lib,state,0))
            self.updates+=1
            check(all(real(code)==ref for code,ref in zip(vals,h[i])),'native recurrence')
            result.append(self.lib.semantic(*vals))
        value=real(self.lib.merge(*result))
        check(value==expected[0]and math.isfinite(value),'head drift')
        self.references+=len(pair)
        return value,expected[1]
    def slow(self,v):
        state=self.byword(())
        for z in v:state=step(self.lib,state,z);self.updates+=1
        return state
    def _one(self,x,role,policy):
        h,e=self.raw(x)
        v=e if policy=='ewma'else h
        target=choose(v,role)
        if self.lib is not None:
            result=self.lib.choose(bits(v),role)
            check(result==target,'threshold')
            target=result
        self.gap[role]=min(self.gap[role],abs(abs(v)-(1/8,7/8)[role]))
        return target
    def decide(self,x,role,policy):
        if not x:return 0
        self.requests+=1
        x=tuple(x)
        if policy=='back':x=x[::-1]
        if policy=='erase':x=(0,)*len(x)
        if policy=='bag':return choose(sum(x),role)
        if policy=='expiry':
            span=(8,1)[role]
            for v in x[-span:][::-1]:
                if v:return 1 if v>0 else 2
            return 0
        picked=self.answer(x,role,policy)
        self.hit.update(bytes([picked,role]))
        return picked
    def details(self):
        return dict(requests=self.requests,native_symbol_steps=self.updates,paired_members_checked=self.references,
         unique=self.raw.cache_info().misses,minimum_gap=[z if math.isfinite(z)else None for z in self.gap],
         digest=self.hit.hexdigest())
class ClockHead(Head):
    def __init__(self,w,bank,engine=None):
        super().__init__(w,engine)
        self.bank=bank
    def run(self,events,mode):
        if mode in ('coupled','reset','reverse','mute'):return super().run(events,mode)
        scores=[0]*6;out={};order=[];count=[]
        for i,e in enumerate(events):
            # F32/HIA packet decoding for unary aggregation. Comparison and
            # count antecedents are carried only by the two frozen cells.
            _,j,v,_=self.emit(0,e,0)
            if j:scores[j]+=v
            if e==15:
                out[i]=self.bank.decide(order,0,mode)
                order=[];count=[];continue
            if e==1:order=[];count=[];continue
            if e in (8,10):
                k=self.bank.decide(count,1,mode)
                if k==1 and e==8:scores[3]+=8
                if k==2 and e==10:scores[3]+=6
            order.append(1 if e in (2,5)else -1 if e in (3,6)else 0)
            count.append(1 if e==7 else -1 if e==9 else 0)
        return scores,out
