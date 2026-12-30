"""Replay every primary choice with a locked native HIA executable."""
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import chooser_score as c
import hia_q38 as h

def main():
    c.verify()
    engine=h.CarryNative()
    report=json.loads((ROOT/'chooser_score.json').read_bytes())
    stamps={}
    for name in c.cases.SPECS:
        measured=json.loads(json.dumps(c.one(name,engine)))
        if measured!=report['experiments'][name]:
            raise ArithmeticError(name)
        stamps[name]=measured['checks']['decision_count']
    if engine.calls!=report['hia_calls']:
        raise ArithmeticError('HIA calls')
    return dict(native=engine.backend,elf=h.ELF,decisions=stamps,calls=engine.calls,external_actions=0)

if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=2))
