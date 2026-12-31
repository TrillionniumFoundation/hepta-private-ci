"""Alternate four-word synthetic order, repeat and failure tests. No Android automation."""
import sys,tempfile,json,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from action_prepare import prepare
from action_local import run
from action_score import verify

def regression(root,visual,prior,code,deps):
    cases=[
      ('repeat','0000',('0000',)*4),
      ('direct','3210',('3210',)*4),
      ('cross','0123',('0123','0123','0132','0123')),
      ('order','1010',('0101',)*4)]
    with tempfile.TemporaryDirectory()as td:
        fixture=Path(td)/'fixture'
        receipt=prepare(cases,root,visual,prior,code,deps,fixture,41289)
        key=json.loads((fixture/'blind.json').read_bytes())
        raw,_,_=run(fixture)
        evidence=verify(key,raw,android=False)
        rejected=[]
        for stage,field in [('ingest','verdicts'),('ingest','packet'),('ingest','order'),('ingest','decoded'),
                            ('interrupt','state'),('undo','counts'),('undo','video'),('read','status'),('read','phase')]:
            trial=copy.deepcopy(raw);trial[stage][field]+='9'
            try:verify(key,trial,android=False)
            except ValueError:rejected.append(stage+'_'+field)
            else:raise ValueError('mutation not detected')
    return dict(backend='desktop-headless-awt',new_phrase_length=4,seed=receipt['seed'],
        summary=evidence,invalid_receipts_detected=rejected)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(regression(*(Path(p).resolve()for p in sys.argv[1:])),sort_keys=True,indent=1))
