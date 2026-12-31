"""Observable grammatical split. No dependence on reference, source, exact quantities or identity."""
from pathlib import Path
import re,sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from model import (D,E,BASE,SLOT,OPS,GAIN,pf,d,Readout,DecimalRead,need,bit,h)
from confluence_budget import budget
ACTIVE='e341701ad2ceb5bccff334ff8454d24a6589af5bee36e996d0b6a1c62180ae70'
LOCATION=(20,2,127)
PRESENT=re.compile(r'\b(now|currently|at present)\b')
PASSIVE=re.compile(r'\s+(?:was|were|has been|have been|had been)\s+(?:'+GAIN+r')\b')
ORIGIN=re.compile(r'\bfrom\s+(?:(?:a|an|the|that|this|our|my|his|her|its)\s+)?([a-z]+)\b')

def flag(text,mode='role'):
    if mode=='bag':return bit(text)
    if mode=='never':return False
    if mode=='always':return True
    need(mode in ('role','passive'))
    body,_=pf.f.split(pf.f.norm(text))
    nums=list(re.finditer(pf.f.DIG,body))
    if len(nums)!=2:return False
    prefix=body[:nums[0].start()]
    now=PRESENT.search(prefix)
    passive=PASSIVE.match(body,nums[1].end())
    if not (now and passive):return False
    if mode=='passive':return True
    anchor=re.findall('[a-z]+',prefix[:now.start()])
    return not anchor or anchor[-1] not in ORIGIN.findall(body[passive.end():])

def load(folder):
    q=Readout((folder/'child.u8').read_bytes(),BASE)
    receipt=json.loads((D/'COMBINED.json').read_bytes())
    need(receipt['joint_dense']['decoded']==ACTIVE and receipt['joint_dense']['errors']==0)
    x=budget.append(q.array)
    need(h(x.tobytes())==receipt['budgeted'] and not x[20,383,5:23].any())
    x[20,383,5]=int(receipt['joint_dense']['trace']>0)
    return Readout(x.tobytes(),ACTIVE)

class Reader:
    def __init__(self,model):
        self.model=model
        self.selected=False
    def __getitem__(self,key):
        action=int(self.model.decisions[key])
        if key!=SLOT or not self.selected:return action
        need(OPS[action]=='add')
        control=self.model.read(*LOCATION)[5]
        return action+int(control)

def execute(model,texts,mode='role',direct=False):
    routing=Reader(model)
    direct_map=model.decisions.copy()
    direct_map[SLOT]=2
    parser=pf.old.Roles()
    cell=DecimalRead(model)
    cache={}
    stream=[]
    for text in texts:
        need(type(text) is str and 0<len(text)<=20000)
        plan=pf.f.shared(text,parser)
        routing.selected=flag(text,mode)
        if direct:head=direct_map if routing.selected else model.decisions
        else:head=routing
        stream.append(pf.execute(cell,cache,plan,head,'main'))
    return stream

def infer(folder,texts):
    return execute(load(Path(folder)),texts)
