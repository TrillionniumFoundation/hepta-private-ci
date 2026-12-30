"""Score the sealed multimodal sweep against the previous sealed text stream and QA labels."""
import sys,json
from pathlib import Path
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'fact_time'))
from acquire import validation,F,detached
from score import gold,normalize
from native import pack,sha
def run(raw,traces,survey):
    x=json.loads(survey.read_bytes())
    baseline=json.loads(traces.read_bytes())
    prev=json.loads((D.parent/'fact_port'/'RESULTS.json').read_bytes())['deployed']
    live=json.loads((D/'SURVEY.json').read_bytes())
    assert x['meta']==live and sha(pack(x['log']))==live['stream']
    assert baseline['meta']==prev and sha(pack(baseline['rows']))==prev['predicted']
    assert prev['model']==live['image']
    inputs=validation((raw/F).read_bytes())
    _,questions=detached(inputs)
    assert sha(pack(questions))==prev['input']==live['input']
    z=Counter()
    uniq={}
    for i,(q,row,(name,a,b)) in enumerate(zip(questions,baseline['rows'],x['log'],strict=True)):
        label,path,guard,why=row
        assert label==name==guard and bool(label)==bool(b)
        ok=gold(inputs[i//3])
        state='silent' if not name else 'right' if normalize(name) in ok else 'wrong'
        z['text_'+state]+=1
        for k,h in [('old',a),('new',b)]:
            z[k+'_'+(state if h else 'silent')]+=1
        if a:
            assert a==b
            z['byte_identical']+=1
        elif b:
            reason='accent' if not name.isascii() else 'long'
            z['restored_'+reason+'_'+state]+=1
            z['restored_'+state]+=1
            if len(name)>32:z['long_names']+=1
        if b:
            assert uniq.setdefault(b,name)==name
            z['names']+=1
            z['symbols']+=len(name)
    assert len(uniq)==live['unique']
    assert z['text_right']==z['new_right']==2530 and z['text_wrong']==z['new_wrong']==240
    print(json.dumps(dict(counts=z,prev=prev['predicted'],stream=live['stream']),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(*map(Path,sys.argv[1:]))
