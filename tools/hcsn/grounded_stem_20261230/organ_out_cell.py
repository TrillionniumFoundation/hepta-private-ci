"""A shared physical receipt state and an unchanged Hepta budget-guard program."""
from hashlib import sha256
from pathlib import Path
import itertools
import json
import math
import sys
import numpy as np
from hepta.hia_agent_assembly import assemble_program
from hepta.hia_program import execute_program
from hepta.hia_program_runtime import HIAProgramTrap

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/'physical_actions.py').is_file() else HERE/'tools/hcsn/grounded_stem_20261230'
sys.path.insert(1,str(BASE.parents[2]))
from tools.hcsn.grounded_stem_20261230 import physical_actions as core
from tools.hcsn.grounded_stem_20261230.scale_cold import load_manifest
from tools.hcsn.grounded_stem_20261230.scale_visit_dense import dense_history
import hia_action

PARENT='e9f36dae92ae1eee229e0b84f73c7b18c2114ef0076b1097ed5241764f7884d6'
GUARD='f9dbaff15d13782ca18761edc581920355f1962ba8c1bec92d3b2f0fcffa4558'
CANON='539c1904f8a2046d9e8e0ad835743e962fe8d67df19ced2d6d6fba64028738be'
VM='110f993f33aafa85cc1108ee44204253820cf668ed65288ff9e7857d5607054f'
# Inputs: local approval, observation, equal, unequal, cancel request, accepted
# receipt, three language bits, two jobs, two serials.
COEFF=((512,512,1024,-1024,-2048,-2048)+(0,)*7,
       (512,512,-1024,1024,-2048,-2048)+(0,)*7,
       (512,-2048,-1024,-1024,1024,512)+(0,)*7,
       (0,)*6+(100,200,300,10,20,1,2))
KEYS=tuple(itertools.product(range(1,4),range(1,3),range(1,3)))


def need(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def check_vm(root):
    manifest=(HERE/'hia_v11_sources.sha256').read_bytes()
    need(digest(manifest)==VM,'HIA source manifest')
    for line in manifest.decode().splitlines():
        pin,name=line.split('  ',1)
        if name.startswith('hepta/'):
            need(digest((root/name).read_bytes())==pin,'unexpected VM dependency')
    import hepta.hia_program
    need(Path(hepta.hia_program.__file__).resolve()==(root/'hepta/hia_program.py').resolve(),'VM origin')


class Budget:
    def __init__(self):
        source=(HERE/'organ_out_guard.hia').read_bytes()
        need(digest(source)==GUARD,'changed HIA budget guard')
        self.program=assemble_program(source)
        self.calls=0
        self.traps=0

    def remaining(self,budget,costs):
        args=[budget,*costs]
        need(len(args)==5 and all(type(k) is int and 0<=k<2**32 for k in args),'u32 budget')
        self.calls+=1
        try:
            observation=execute_program(self.program,'remaining',args)
        except HIAProgramTrap:
            self.traps+=1
            raise
        need(observation['program_sha256']==CANON and observation['status']=='returned' and
             observation['values']==[budget-sum(costs)],'HIA remaining mismatch')
        return observation['values'][0]


def code(key,bits):
    need(len(key)==3 and all(type(v) is int for v in key) and tuple(key) in KEYS,'wrong receipt key')
    need(len(bits)==6 and all(type(v) is int and v in (0,1) for v in bits),'binary evidence')
    return tuple(bits)+tuple(int(k==j) for k,m in zip(key,[3,2,2],strict=True) for j in range(1,m+1))


def observed(key,actual,claim,approved):
    need(type(actual) is int and type(claim) is int,'local integer observations')
    return code(key,(approved,1,int(actual==claim),int(actual!=claim),0,0))


def revoke(key,ack,approved):
    prior=int(type(ack) is tuple and len(ack)==5 and ack[:3]==key and ack[3]==1 and ack[4] in (1,2))
    return code(key,(approved,0,0,0,1,prior))


class Cell:
    def __init__(self,root):
        p=core.r.program_for('0.1B')
        report=json.loads((BASE/'scale_results.json').read_bytes())['scales']['0.1B']
        need(report['ordered_f32_sha256']==PARENT,'parent profile')
        original,_=load_manifest(root/'0.1B',report,p)
        c=p.config
        w,slots=core.write(original,c)
        template=core.digest(w,p)
        projection=w['input_projection.weight'].astype(np.float64)
        gain=(64./c.width)*math.sqrt(1./64+c.rms_eps)*core.GAIN
        need(c.layers==24 and c.width==1024 and not np.any(w['heads.ACT.bias']),'unexpected trunk')
        extra=0
        for i,coeff in enumerate(COEFF):
            a=np.zeros(32)
            a[:13]=np.asarray(coeff)*5.
            drive=((a@projection.T)*gain).astype('<f4')
            for name,row in [('blocks.0.drive.weight',drive),('heads.ACT.weight',slots[i])]:
                extra+=int(np.count_nonzero(w[name][i]!=row))
                w[name][i]=row
        self.w,self.c=w,c
        self.info=dict(parent=PARENT,template=template,child=core.digest(w,p),parameters=report['parameters'],
                       layers=c.layers,changed_vs_template=extra,coefficients=COEFF,
                       changed_vs_parent=sum(int(np.count_nonzero(v!=original[k])) for k,v in w.items()
                                             if v is not original[k]))

    def forward(self,events):
        a=np.asarray(events)
        need(a.ndim==2 and a.shape[1]==13 and a.dtype.kind in ('u','i') and
             np.logical_or(a==0,a==1).all(),'binary events')
        for i,j in [(6,9),(9,11),(11,13)]:
            need(np.all(a[:,i:j].sum(axis=1)==1),'one hot address')
        x=np.zeros((len(a),32))
        x[:,:13]=a/5.
        x[:,-1]=np.sqrt(1.-(x*x).sum(axis=1))
        x=x.astype('<f4')
        raw=np.zeros((len(a),4),dtype='<f4')
        for start in range(0,len(a),128):
            block=x[start:start+128]
            h=dense_history(self.w,self.c,block[:,None])[:,0]
            raw[start:start+len(h)]=h@self.w['heads.ACT.weight'].T+self.w['heads.ACT.bias']
        logits,errors=core.decode(raw)
        need(np.array_equal(logits,a@np.asarray(COEFF).T),'physical decoder disagreement')
        outputs=[]
        for row in logits.tolist():
            ix,scores=hia_action.choose([[v] for v in row[:3]],[1],2048,1)
            need(row[:3]==scores,'HIA score mutation')
            identifier=row[3]
            key=identifier//100,(identifier//10)%10,identifier%10
            need(key in KEYS,'bad physical address')
            outputs.append(None if ix<0 else (*key,2 if ix==2 else 1,ix+1))
        return outputs,dict(events=len(a),hia_gates=len(a),decoded=int(logits.size),mismatches=0,
                           error=float(errors.max()),limit=float(.45*core.SEP),
                           input_sha256=digest(x.tobytes()),physical_sha256=digest(raw.tobytes()))
