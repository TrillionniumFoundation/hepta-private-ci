"""Generate locked families and independent draws using only words until release."""
from wires import *
import random
FILES=('PINS.json','PROTOCOL_ZH.md','wires.py','freeze.py','evaluate.py',
       '../hia_theta.py','../clock_transfer/model.py','../circuit_edit/edit.py')
def lock():return {x:sha((HERE/x).read_bytes()) for x in FILES}
def words(folder,lang,split):
    return json.loads((folder/(lang+'-'+split+'.json')).read_bytes())
def dump(path,obj):
    with path.open('xb') as f:f.write(pack(obj))
def locked():
    assert lock()==json.loads((HERE/'LOCK.json').read_bytes())
def train(folder):
    locked()
    out={}
    for lang in PINS:
        source=words(folder,lang,'train')
        arms,log=Circuit(lang,source).build()
        out[lang]=dict(source=sha(pack(source)),weights=arms,report=log)
    return out
def predictions(lang,source,bank):
    rows=[visible(lang,row) for row in source]
    obj={name:list(read(lang,rows,name,bank)) for name in MODES}
    for k in obj:
        assert set(obj['frozen'])<=set(obj[k])
    assert obj['share']==obj['direct'] and obj['guard']==obj['guard_direct']
    return obj
def prepare(folder,model):
    out={}
    for lang in PINS:
        for split in ('dev','test'):
            source=words(folder,lang,split)
            preds=predictions(lang,source,model[lang]['weights'])
            added=sorted(set(preds['guard'])-set(preds['frozen']))
            out[lang+'-'+split]=dict(n=len(source),source=sha(pack(source)),
                number=len(added),added=sha(pack(added)),all_predictions=sha(pack(preds)))
    return out
def sampling(facts):
    sample=random.SystemRandom()
    return {lang:sorted(sample.sample(range(z['number']),z['number']//2))
            for lang in PINS for z in [facts[lang+'-test']]}
if __name__=='__main__':
    action=sys.argv[1]
    if action=='lock':dump(HERE/'LOCK.json',lock())
    else:
        path=Path(sys.argv[2])
        if action=='train':dump(HERE/'WEIGHTS.json',train(path))
        if action=='predict':
            locked()
            reports=prepare(path,json.loads((HERE/'WEIGHTS.json').read_bytes()))
            dump(HERE/'DECISIONS.json',reports)
            dump(HERE/'SAMPLES.json',sampling(reports))
