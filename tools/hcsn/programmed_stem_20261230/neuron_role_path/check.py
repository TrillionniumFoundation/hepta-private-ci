"""Cross-check the fixed role experiment with a scalar Python reconstruction."""
from pathlib import Path
import json,sys,math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from neuron_task import compile as C
from packet import gate,calibrate,expected,Q,E
from calendar_form.contract import require,canonical,envelope

TASK=ROOT.parent/'neuron_task'
FILES=('trace.rs','bind.rs','role.rs','replay.py','packet.py','check.py','PROTOCOL_ZH.md')
PINS={'NATIVE':'e03c32b44ec342bf5cd9084a2990d424e9a8e1aede1ab93da676b3a9b7139cd6',
      'LOCK':'6b2dfbb5d1da2495d2315f17746198a6f0383bfdce803d5f15d576b99f9bd36b'}


def save(name,obj,write):
    raw=canonical(obj)+b'\n'
    path=ROOT/(name+'.json')
    if write and not path.exists():
        with path.open('xb') as f:
            f.write(raw)
    require(raw==path.read_bytes())
    print(name,len(raw),C.digest(raw),flush=True)
    return C.digest(raw)


def lock(write=False):
    C.prior()
    for key,h in PINS.items():
        require(C.digest((TASK/(key+'.json')).read_bytes())==h)
    for f,h in json.loads((TASK/'LOCK.json').read_bytes())['files'].items():
        require(C.digest((TASK/f).read_bytes())==h)
    return save('LOCK',envelope(parent=PINS,source=C.SOURCE,external_actions=0,
             files={name:C.digest((ROOT/name).read_bytes()) for name in FILES},
             synthetic=True),write)


def evidence(forecast):
    # For the four terminal symbols each hidden coordinate is fully saturated.
    # The last symbol before them is 9. Class k has logit (1-2*d_H(k,symbol))*Q.
    def logit(k,symbol):
        return Q*(1-2*(k^symbol).bit_count())
    result=[]
    for n,(a,b) in enumerate([(9,4),(4,4),(4,6),(6,6)],2047):
        error=max(abs(logit(k,b)-(logit(k,a) if forecast else 0)) for k in range(10))
        reject=gate(error)>0 or n not in (2048,2049)
        confidence,ood=(1_000_000-gate(error),gate(error)) if n in (2048,2049) else (0,1_000_000)
        role=(9 if reject else b) if forecast else None
        result.append([n,b,error,confidence,ood,reject,role])
    return result


def check(data,write=False):
    seal=lock(write)
    legacy=json.loads((TASK/'NATIVE.json').read_bytes())['native']
    base=legacy['runtime']
    require(data['authority']=='DENY_ALL' and data['external_actions']==0)
    ref=data['reference']
    revised=data['forecast']
    require(ref['stream']==revised['stream'] and ref['binding']!=revised['binding'])
    require(ref['manifest']==base['manifest']!=revised['manifest'])
    require(revised['calibration']==calibrate() and ref['calibration'] is None)
    observed=expected()
    require(C.digest(E.packets()[0])==legacy['source'])
    labels=[v[0] for req in legacy['classes'] for v in req]
    for name in ('reference','forecast'):
        f=name=='forecast'
        run=data[name]
        require(run['input']==legacy['source'] and run['weights']==base['weights'])
        require(run['authority']=='DENY_ALL' and run['external_actions']==0)
        require(run['ticks']==run['generic_denials']==2050)
        require(run['committed_role_steps']==2050*int(f) and run['resource_failures']==0)
        require(run['rollovers']==run['recoveries']==2 and run['corrupt_or_stale']==2*int(f))
        require(run['sentinels']==evidence(f))
        require(run['signal_non_abstain']==run['role_non_abstain']==([[2048,4]] if f else []))
        prefix=run['old96']
        require(prefix['chain']==base['activation_chain'] and prefix['all_abstentions']==96)
        require(prefix['details']==observed[name] and [row[0] for row in observed[name]]==labels)
        require(prefix['active']==sum(y>=0 for y in labels))
        require(prefix['would_pass_error_only']==sum(v[2]==0 for v in observed[name]))
    require(all(e>=2*Q for _,e,_ in observed['reference']))
    cap=((16*Q)-1)//1_000_000
    require(gate(cap)==0 and gate(cap+1)==1)
    temporal={}
    for name,rows in observed.items():
        temporal[name]=dict(min_error=min(v[1] for v in rows),max_error=max(v[1] for v in rows),
                            pass_error_only=sum(v[2]==0 for v in rows),pass_time=0)
    return save('RESULTS',dict(data,lock=seal,diagnosis=temporal,maximum_passing_error_q24=cap),write)


if __name__=='__main__':
    data=json.loads((ROOT/'RESULTS.json').read_bytes())
    for key in ('lock','diagnosis','maximum_passing_error_q24'):
        data.pop(key)
    check(data)
