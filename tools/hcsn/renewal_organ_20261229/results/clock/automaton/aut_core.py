"""Authored HCSN feedback circuits. No transition rule is consulted by inference."""
from dataclasses import dataclass
from pathlib import Path
import sys,math,struct,hashlib,json
import numpy as np
from hcsn.leased_stem_20261230.model import Stem,HCSNConfig,parameter_manifest,from_tolerance

HERE=Path(__file__).resolve().parent
PROGRAM='1b1d5063f4334ebbf72d3ecfc63abe685fcefc5fa1fa92c4e36414db02983e4a'
SOURCE='9a43c839ee50747c1157ec40f3a5eb969a3ab822f1e8d7de2ee4f64bd91f484b'
START=12
D=math.exp(-.75)
GAMMA=(math.exp(-2)+math.exp(-3))/2

def require(ok,reason='range'):
    if not ok:raise ValueError(reason)

def bits(x):
    return struct.unpack('<Q',struct.pack('<d',float(x)))[0]

class Wire:
    def __init__(self,deps):
        base=Path(deps).resolve(strict=True)
        raw=(HERE/'compiler.json').read_bytes()
        require(hashlib.sha256(raw).hexdigest()=='71174089ce4283d112b10fb003731d53a002ee6311a1b4a884063d18683bb13f')
        lock=json.loads(raw)
        for name,oid in lock['files'].items():
            data=(base/name).read_bytes()
            require(hashlib.sha1(('blob %d'%len(data)).encode()+b'\0'+data).hexdigest()==oid,name)
        sys.path.insert(0,str(base))
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program_runtime import _Machine,execute_program
        p=assemble_program((HERE/'aut.hepta').read_text())
        require(p.sha256==PROGRAM)
        self.program=p;self.machine=_Machine;self.execute=execute_program
        self.vm=None
        self.calls=self.steps=0
    def route(self,values,guard):
        require(0<len(values)<=16 and math.isfinite(guard)and guard>=0)
        raw=bits(guard)
        acc=0
        for x in values:
            if self.vm is None or self.vm.steps>999900:
                self.vm=self.machine(self.program,1000000,4096,None,256)
            before=self.vm.steps
            acc,valid=self.vm.invoke(self.vm.functions['wire'],(acc,bits(x),raw))
            self.calls+=1;self.steps+=self.vm.steps-before
            require(valid==1,'insufficient margin')
        return acc

def digits(x,m):
    return [1. if x>>i&1 else -1. for i in range(m-1,-1,-1)]

def base(width):
    c=HCSNConfig(width=width,layers=1)
    core={s['name']:np.zeros(s['shape'],np.float32)for s in parameter_manifest(c)
          if not s['name'].startswith('heads.')}
    core['blocks.0.time.bias'][:]=48
    core['blocks.0.drive.bias'][:]=64
    read=np.zeros((28,c.width+7),np.float32)
    read[4:8,c.width:c.width+4]=np.eye(4)
    return c,core,read

def authored(c,core,read,theta,label):
    if theta:
        rates=(2.,3.);weights=(.5,.5)
    else:
        mem=from_tolerance(.05)
        rates=mem.rates;weights=mem.weights
    return Stem(c,core,read,rates,weights,contract=label)

def transition_head(tape,m,b,theta,width):
    r=len(tape)
    mat=np.array([digits(q,b)for q in tape],np.float64).T
    read=np.zeros((b,width+7),np.float64)
    if not theta:read[:,m:m+r]=mat
    else:
        g=D/GAMMA
        read[:,m:m+r]=(1+g*(1-GAMMA))*mat
        read[:,width]=-1.5*g*mat.sum(axis=1)
        read[:,width+1:width+1+r]=1.5*g*mat
    return read.astype('f4')

@dataclass(frozen=True)
class Circuit:
    model:Stem
    feedback:int
    input_width:int
    guard:float
    states:int=2
    symbols:int=1
    def advance(self,wire,state,previous,event=0,*,elapsed=1.):
        require(type(previous)is int and 0<=previous<self.states)
        require(type(event)is int and 0<=event<self.symbols)
        m=self.feedback+self.input_width
        x=np.zeros(32)
        x[:m]=digits(previous,self.feedback)+digits(event,self.input_width)
        y,s,f=self.model.step(x,state,elapsed=elapsed)
        v=y[START:START+self.feedback]
        next_word=wire.route(v,self.guard)
        require(next_word<self.states,"unused feedback code")
        return s,next_word,float(min(abs(v)))

def compile_map(table,theta=False):
    """Limit to 256 state/symbol addresses in this compact program."""
    q=len(table);a=len(table[0])
    require(q>=2 and a>=1 and all(len(row)==a for row in table)and q*a<=256)
    b=(q-1).bit_length();e=(a-1).bit_length();m=b+e
    require(b<=16 and m<=32 and (not theta or q*a<=3))
    tape=[v for row in table for v in row]
    require(all(type(i)is int and 0<=i<q for i in tape))
    r=q*a
    c,core,w=base(max(4,m+r))
    core['input_projection.weight'][:m,:m]=np.eye(m)
    scale=64*math.sqrt(m/c.width+c.rms_eps)
    for index in range(r):
        u,v=divmod(index,a)
        pattern=digits(u,b)+digits(v,e)
        core['blocks.0.drive.weight'][1+index,:m]=-scale*np.array(pattern)
        core['blocks.0.drive.bias'][1+index]=64*(m-1)
        core['blocks.0.out.weight'][m+index,0]=1
        core['blocks.0.out.weight'][m+index,1+index]=-1
    w[START:START+b]=transition_head(tape,m,b,theta,c.width)
    label=f'feedback-binary/{q}/{a}/{int(theta)}'
    return Circuit(authored(c,core,w,theta,label),b,e,.10 if theta else .03,q,a)

def write_edge(circuit,address,target):
    """Update only signed readout columns bound to one local address."""
    _,q,a,theta=circuit.model.contract.split('/')
    q,a=int(q),int(a)
    u,v=address
    require(type(u)is int and type(v)is int and type(target)is int and
            0<=u<q and 0<=v<a and 0<=target<q)
    b=circuit.feedback;m=b+circuit.input_width
    model=circuit.model
    width=model.config.width
    read=model.readout.copy()
    w=read[START:START+b]
    columns=w[:,m:m+q*a]
    require(np.all(columns!=0))
    signs=np.where(columns>0,1.,-1.)
    signs[:,u*a+v]=digits(target,b)
    if int(theta):
        g=D/GAMMA
        w[:,m:m+q*a]=(1+g*(1-GAMMA))*signs
        w[:,width]=-1.5*g*signs.sum(axis=1)
        w[:,width+1:width+1+q*a]=1.5*g*signs
    else:
        columns[:]=signs
    return Circuit(model.replace_readout(read),b,circuit.input_width,circuit.guard,q,a)

def oscillator(period,guard=1e-12):
    """One boundary/ready pair, one returned bit. No external clock feature."""
    require(type(period)is int and 2<=period<=128)
    c,core,w=base(4)
    core['input_projection.weight'][0,0]=1
    core['input_projection.bias'][1]=.8125
    core['blocks.0.drive.bias'][0]=0
    core['blocks.0.drive.weight'][0,0]=-64
    core['blocks.0.out.weight'][2,0]=1
    # Since 3*(31/48-3/8)=13/16, logit=3*(threshold-z).
    high=D**(period-1)*(.311-.262*(1-D**(period-1))/4)
    low=D**(period-2)*(.2418-.364*(1-D**(period-2))/4)
    require(high<low)
    w[START,1]=-1
    w[START,2]=1
    w[START,-1]=3*(high+low)/2
    return Circuit(authored(c,core,w,False,'single-feedback-oscillator'),1,0,guard)
