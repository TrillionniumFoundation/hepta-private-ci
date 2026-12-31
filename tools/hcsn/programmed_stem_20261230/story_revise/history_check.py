"""Replay the physical policies on known history, including the two-counter rollout log."""
from pathlib import Path
from decimal import Decimal
import json,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from transfer import D,decide,capture,pack,h
from grade_new import grade,answer
def main(raw,scores,stage):
    assert [answer(x) for x in ['4',' -5 (items) ','1,234.5.','2 (xx) and 4 (yy)','2/3','2,34','15 (miles per hour).']]==[
       4,-5,Decimal('1234.5'),None,None,None,15]
    xs=capture(raw)
    events,report=decide(xs,scores,stage)
    labels=[Decimal(str(y['Answer'])) for y in json.loads(raw.read_bytes())]
    out=grade(['old']*len(xs),labels,events)['all']
    del out['pass_main']
    assert out['scores']=={k:dict(v,n=len(xs)) for k,v in json.loads((D/'HISTORY.json').read_bytes())['scores'].items()}
    print(json.dumps(dict(report=report,verify=out),indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
