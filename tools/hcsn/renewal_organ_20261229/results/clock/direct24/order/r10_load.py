"""Readout lineage and byte-exact deployment in an isolated, trusted process."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r10_release import f,c,sha,need,live,source,next_table
from r9_artifact import CHILD
DATA='bcfa6ba96cd8162f681108a8a6260809b7a64021d940cae6edf333fb118139ea'
def receipt():
    raw=(HERE/'r10_release.json').read_bytes()
    need(sha(raw)==DATA,'R10 receipt')
    return json.loads(raw)
def main():
    q=receipt()
    base=f.origin()[-1]
    old=source()['picks']
    before=live.install(base,old)
    w=live.install(base,next_table(old,q['changed']))
    need(q['before']==sha(before)and q['after']==sha(w),'field')
    return dict(source=DATA,cell=CHILD,sha256=sha(w),length=len(w),u8_hex=w.hex(),previous=sha(before),cursor='r9_live')
def load(cell):
    z=json.loads((HERE/'r10_weights.json').read_bytes())
    need(z==main()and cell.identity==CHILD,'child and field')
    return bytes.fromhex(z['u8_hex'])
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
