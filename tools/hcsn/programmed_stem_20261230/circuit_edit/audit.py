"""Post-hoc paired diagnostics for frozen predictors. No new model or selection."""
import json,sys
from pathlib import Path
from edit import HERE,norm,sensor,seed,decode,version,Field
from score import expected,compare,metrics
from extended import freeze
from readout import Readout

def layers(field):
    current=seed()
    versions=[current.copy()]
    while True:
        incoming=field.proposals(current,True)
        if not incoming:return versions
        for patch in incoming:
            for key in patch:current[key]=field.ticks[2]
        versions.append(current.copy())

def run(path):
    assert freeze()==json.loads((HERE/'EXTEND_LOCK.json').read_bytes())
    base=json.loads((HERE/'TRAIN.json').read_bytes())
    extra=json.loads((HERE/'EXTEND_TRAIN.json').read_bytes())
    v=layers(Field(path))
    assert [version(w) for w in v[1:]]==[r['version'] for r in base['journal']['unguarded']['rounds']]
    assert version(v[1])==base['fingerprints']['once']
    pairs=[('frozen','full'),('frozen','slot'),('once','unguarded'),('isolated','unguarded'),
        ('frequency','unguarded'),('slot','unguarded'),('old_pairs_once','old_pairs'),
        ('all_prefixes','slot'),('all_prefixes_pairs','old_pairs')]
    result={}
    for split in ('dev','test'):
        data=json.loads((path/(split+'.json')).read_bytes())
        ps=[norm(z[0] for z in row) for row in data]
        words={k:Readout(k) for k in extra['rows']}
        pred={k:[read.predict(p) for p in ps] for k,read in words.items()}
        sequence=[[decode(sensor(p),w,control=True) for p in ps] for w in v]
        assert sequence[-1]==pred['unguarded']==pred['static_closure']
        y=[expected(p,row,False) for p,row in zip(ps,data,strict=True)]
        yc=[expected(p,row,True) for p,row in zip(ps,data,strict=True)]
        result[split]=dict(truth_disagreements=sum(a!=b for a,b in zip(y,yc,strict=True)),
            diagnostics={a+'_to_'+b:compare(y,pred[a],pred[b]) for a,b in pairs},
            unguarded_sequence=[metrics(y,z) for z in sequence],
            unguarded_steps=[compare(y,a,b) for a,b in zip(sequence,sequence[1:])])
    return result

if __name__=='__main__':print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=1))
