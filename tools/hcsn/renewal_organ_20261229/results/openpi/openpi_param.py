"""Direct parameter fields. All scores have odd offsets in operational mode."""
from pathlib import Path
import sys,json,hashlib,struct,base64
HERE=Path(__file__).resolve().parent
FIELDS={
 'subject':(
 'current noun_edge det_left object_left coordinated unit_or_attr place_role prior_focus pronoun plain bound one',
 (12,10,4,6,4,-6,-12,6,18,4,4,-23)),
 'place':(
 'explicit typed target follows leading source modifier default prior shared self one',
 (12,10,10,2,8,-20,-8,12,8,10,-42,-9)),
 'link':(
 'before near clause destination active previous same_slot cross_slot typed_source moving focus one',
 (4,2,4,4,2,6,2,8,-4,4,2,-5)),
 'commit':(
 'concrete subject move focus direct shared old same_place from_context removed changed one',
 (10,10,4,2,6,4,-4,-8,-4,6,4,-23)),
 'emit':(
 'mover imperative concrete destination typed neither duplicate implicit focus container questionable one',
 (8,4,6,6,6,-10,-12,6,4,-4,-6,-17))
}
def code(*q):
    if len(q)!=11:raise ValueError('arity')
    return 2048+sum(int(bool(v))<<i for i,v in enumerate(q))
def bits(k):
    return [(k>>i)&1 for i in range(12)]
def analytic(v):
    return tuple(sum(a*b for a,b in zip(v,bits(k)))for k in range(4096))
def tablehash(tab):
    return hashlib.sha256(struct.pack('<4096h',*tab)).hexdigest()
def verify(vals):
    sys.path.insert(0,str(HERE.parents[1]))
    from process_life import compile_gate,frozen
    import numpy as np
    import mq_synapse as syn
    from lexical_projection import masks
    from core_small import step
    z=syn.seq(masks())
    proof={}
    for name,(features,weights)in vals.items():
        raw=frozen(weights,features.split())
        pin=json.loads(raw)
        expected=analytic(weights)
        checks=[]
        for d,w in ((24,1024),(30,2048),(38,2560)):
            a,p=compile_gate(raw,d)
            if tuple(a.tolist())!=expected or p['margin']<.9:raise ArithmeticError('integer')
            # Remove inter-tick state in a second actual scan. The last tick cannot retain the code.
            y=syn.rows(w,d)
            x=z*np.float32(w**.5/8)
            x/=np.sqrt((x*x).sum(-1,keepdims=True)/w+np.float32(1e-6))
            drive=x@y['drive.weight'][:,:32].T+y['drive.bias']
            f=np.frombuffer(base64.b64decode(pin['readout'][str(d)]['f32']),'<f4')
            for t in range(5):
                u=np.full((4096,41),.5,dtype='f4')
                b,_=step(u,u,drive[:,t])
            erased=6*(b-.375)@f*np.float32(d**-.5)
            if np.max(np.abs(erased))>=.25:raise ArithmeticError('erase')
            checks.append(dict(**p,erased_peak=float(np.max(np.abs(erased)))))
        proof[name]=dict(assignment=pin,checks=checks,short_sha=tablehash(expected))
    return proof
def read(proof):
    banks={}
    for name,rec in proof.items():
        q=rec['assignment']
        if q['names']!=FIELDS[name][0].split() or len(q['coefficients'])!=12:raise ValueError(name)
        row=analytic(q['coefficients'])
        if any(p['sha']!=tablehash(row)for p in rec['checks'])or len(rec['checks'])!=3:raise ValueError('bank')
        banks[name]=row
    if set(banks)!=set(FIELDS):raise ValueError('missing')
    return banks
if __name__=='__main__':
    print(json.dumps(verify(FIELDS),indent=1,sort_keys=True))
