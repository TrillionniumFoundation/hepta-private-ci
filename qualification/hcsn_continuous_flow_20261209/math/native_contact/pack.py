"""Export the pinned weights and the labeled calibration split. Test labels stay local."""
from pathlib import Path
import numpy as np,sys,hashlib,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from label_audit.audit import raw_data
def sha(b):return hashlib.sha256(b).hexdigest()
def pack(root,exe,out):
    p=root/'codex-rs/hepta-neuron'
    model=(p/'fixtures/hcsn-pen-phase-v1.bin').read_bytes()
    rows=(p/'fixtures/hcsn-pen-phase-v1-rows.bin').read_bytes()
    assert sha(model)=='2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74'
    assert sha(rows)=='284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10'
    x,y,s=raw_data(exe/'inputs')
    keep=s!=0
    parts=[model,rows,x[keep].tobytes(),y[s==1].astype('u1').tobytes()]
    z=json.loads((HERE.parent/'pulse_scan/COMPACT_RESULT.json').read_text())
    bank=exe/'pulse_scan/run001/bank.npz'
    compact=exe/'pulse_scan/compact/COMPACT.npz'
    assert sha(bank.read_bytes())==z['bank'] and sha(compact.read_bytes())==z['weights']
    a=np.load(bank);b=np.load(compact)
    parts.append(a['table'][:,:2].astype('<f8').tobytes())
    for seed in ['123','456','789']:
        code=seed+'_Exact_greedy_'
        parts.append(a[seed+'_proto'].astype('<f8').tobytes())
        parts.extend(b[code+k].astype(dt).tobytes() for k,dt in [('pick','<u2'),('W','<f8'),('b','<f8')])
    packet=b''.join(parts)
    out.write_bytes(packet)
    print(len(packet),sha(packet),list(map(len,parts)))
if __name__=='__main__':pack(*map(Path,sys.argv[1:]))
