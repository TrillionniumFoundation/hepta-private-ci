"""Offline check with an explicit side-by-side comparison against the signed research output."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_time'))
from acquire import validation,F,detached
from score import gold,normalize
from native import pack,sha
def run(raw,src,traces,second):
    ref=D.parent/'fact_names'
    z=json.loads(traces.read_bytes())
    deployed=json.loads(second.read_bytes())
    pin=json.loads((D/'NAMES.json').read_bytes())
    assert z['meta']['model']==pin['source'] and deployed['meta']['model']==pin['deployed']
    inputs=validation((raw/F).read_bytes())
    groups,q=detached(inputs)
    info=json.loads((ref/'PROPOSALS.json').read_bytes())
    decision=json.loads((ref/'DECISIONS.json').read_bytes())
    assert z['meta']['input']==info['questions']==sha(pack(q))
    assert z['meta']['predicted']==sha(pack(z['rows']))
    assert deployed['meta']['input']==z['meta']['input']
    assert deployed['meta']['predicted']==sha(pack(deployed['rows']))
    def read(name,h):
        b=(src/name).read_bytes()
        assert sha(b)==h
        return json.loads(b)
    a=read('direct_answers.json',info['parts']['direct']['answers'])
    flags=read('direct_action.json',decision['stream']['direct']['outputs'])['confirmed']
    counts=Counter()
    for i,((label,path,cleared,why),(child,cp,guard,status),original,bit) in enumerate(
            zip(z['rows'],deployed['rows'],a,flags,strict=True)):
        assert label==(original[0] if bit else None)
        if label:assert path==original[1]
        assert cleared==label and child==guard
        if child:assert cp==path
        assert not guard or label==guard
        right=gold(inputs[i//3])
        state='silent' if not label else 'right' if normalize(label) in right else 'wrong'
        counts['before_'+state]+=1
        counts['after_'+(state if guard else 'silent')]+=1
        if label and not guard:counts['withheld_'+state]+=1
    assert counts['before_right']==2618 and counts['before_wrong']==383
    print(json.dumps(dict(metrics=counts,run=z['meta'],deployed=deployed['meta']),sort_keys=True,indent=1))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
