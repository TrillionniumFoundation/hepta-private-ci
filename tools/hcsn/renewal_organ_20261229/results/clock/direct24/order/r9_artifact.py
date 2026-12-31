"""Byte-exact third readout. Verify r9_check before using as a reviewed policy."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_recover import c,f,live,sha,need
from r9_shift import LOCK,source
CHILD='cfe9803add7021c957f86486ca1d48a2c96cac96f4ecd418c60a664bfe61d11b'
def main():
    z=source()
    previous=f.origin()[-1]
    w=live.install(previous,z['picks'])
    need(sha(w)==z['after']and sha(previous)==z['previous'],'parent and field identity')
    return dict(source=LOCK,previous=sha(previous),core=c.CORE,cell=CHILD,
               sha256=sha(w),u8_hex=w.hex(),length=len(w),cursor='r9_live')
def load(cell):
    q=json.loads((HERE/'r9_weights.json').read_bytes())
    need(q==main()and cell.identity==CHILD,'wrong child or readout')
    return bytes.fromhex(q['u8_hex'])
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
