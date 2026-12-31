"""Reconstruct fixed F32 gates and their timed child without a platform matrix inverse."""
import base64,zlib,hashlib,json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import timed_cell as timer
from timed_cell import f,h,need,model

def digest(x):
    return hashlib.sha256(x).hexdigest()

def basis(p):
    keys=np.vstack([f.codes(),timer.tags()])
    scale=float.fromhex('0x1.6a0cdd3ceb3bfp-2')
    pair=[np.flatnonzero(t) for t in keys]
    w=np.asarray([(-scale*(p[:,i]+p[:,j])).astype('<f4') for i,j in pair])
    need(digest(w)=='3fc0ae638b37fc24995cc8b5e40e5435dc8c8b8e87ad48a1bed60252f7ca7dda','basis')
    return w

def gates(p):
    w=basis(p)
    raw=base64.b64decode((HERE/'gate_residual.b64').read_bytes().strip(),validate=True)
    need(0<len(raw)<=40000,'size')
    correction=zlib.decompress(raw)
    need(len(correction)==w.nbytes and digest(correction)=='87afb025e0b156f74567f28c2cfa84325abf68cf484a214910b05f86c783e0db','residual')
    w.view('<u4')[:]^=np.frombuffer(correction,dtype='<u4').reshape(w.shape)
    need(digest(w)=='1bca5e84dc53d255e898b5e3987da58262072acf9f25e14ac7e04a6eaed1dc86','gate')
    return w

def export(path):
    bank=model.bind(path)
    g=timer.attach(bank)[0].w['blocks.0.gate.weight'][:76]
    need(digest(g)=='1bca5e84dc53d255e898b5e3987da58262072acf9f25e14ac7e04a6eaed1dc86','reference')
    ideal=basis(bank.w['input_projection.weight'].astype(float))
    data=np.bitwise_xor(g.view('<u4'),ideal.view('<u4'))
    return base64.b64encode(zlib.compress(data.tobytes(),9))+b'\n'

def recover(path,out,child):
    need(path.stat().st_size==403296368,'size')
    base=h.frozen('origin_replay.json')
    spec=h.frozen('star_isolated.json')['manifest']
    target=h.frozen('timed_cell.json')
    x=np.memmap(path,mode='c',dtype='<f4')
    original=digest(x)
    need(original in [v['pin'] for v in base['desktop']]+[spec['pin']],'unlisted')
    t={}
    offset=0
    for item in f.r.program_for('0.1B').specs:
        n=int(np.prod(item.shape))
        t[item.name]=x[offset:offset+n].reshape(item.shape)
        offset+=n
    need(len(x)==offset,'layout')
    rows=gates(t['input_projection.weight'].astype(float))
    gate=t['blocks.0.gate.weight']
    val=t['blocks.0.out.weight']
    digits=np.asarray(spec['digits'],dtype=np.int64).reshape(608,2)
    coef=f.view(digits).T.astype('<f4')*np.float32(spec['scale'])
    def difference(a,b):
        return int(np.count_nonzero(a.view('<u4')!=b.view('<u4')))
    changes=[difference(gate[:72],rows[:72]),difference(val[f.OUT,:72],coef)]
    gate[:72]=rows[:72]
    val[f.OUT,:72]=coef
    def save(pin,to):
        need(digest(x)==pin,'reconstruction')
        with to.open('xb') as file:
            file.write(x)
        need(digest(np.memmap(to,mode='r',dtype='<f4'))==pin,'disk')
    save(spec['pin'],out)
    gate[timer.COLS]=rows[72:]
    t['blocks.0.gate.bias'][timer.COLS]=-52.
    t['blocks.0.drive.bias'][timer.COLS]=.55
    val[timer.ROWS,timer.COLS]=np.float32(timer.t.W*256)*np.float32(target['gate']['scale'])
    save(target['output'],child)
    need(digest(np.memmap(path,mode='r',dtype='<f4'))==original,'input mutated')
    return dict(numpy=np.__version__,source=original,changes=changes,parent=spec['pin'],child=digest(x))

if __name__=='__main__':
    if sys.argv[1]=='export':
        sys.stdout.buffer.write(export(Path(sys.argv[2])))
    else:
        print(json.dumps(recover(*map(Path,sys.argv[1:])),sort_keys=True))
