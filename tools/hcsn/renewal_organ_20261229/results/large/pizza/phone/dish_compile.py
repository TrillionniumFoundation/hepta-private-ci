"""Restore categorical rows from the actual signed F32 task readouts. CPU, no training."""
from pathlib import Path
import json,hashlib,sys,base64
import numpy as np
from hcsn.direct_stem_20261227.program import DirectProgram
from hcsn.leased_stem_20261230.model import affine_coefficients
PINS={'0.1B':'2d73822c1093a3f7746da99e37c872965bd42843bf796acf5ba4f9e7611fa750',
      '0.5B':'b93a688228ff606736ae6ecb5e2e76eb2e7218c82742628ace77e7c73a2889c4'}
def check(ok):
    if not ok:raise ValueError('compile')
def sha(b):return hashlib.sha256(b).hexdigest()
def pinned(path,fp):
    obj=path.read_bytes()
    check(sha(obj)==fp)
    return json.loads(obj)
def wire(d):
    return pinned(d/'pizza_panel_wire.json','d2f83c9bbf286a92a917866fe506760bc499b4c53c3aa289cf71ab03f284b84b')
def extract(path,size):
    check(sha(path.read_bytes())==PINS[size])
    p=DirectProgram(size)
    check(p.compiler_hash=='5de6d87a9d38700edb65766c1f2129bbd8a47b405b276b5b78191dea9f67f081')
    with np.load(path,allow_pickle=False)as f:
        readout=f['readout']
        check(readout.dtype==np.dtype('<f4')and readout.shape==(16,p.config.width))
        check(not np.any(f['bias'])and f['rows'].tolist()==[12,13,14,15,4,20,21,22,0,1,8,9,10,5,6,16])
        reconstructed=(2048.*readout.astype('f8')@p.basis[:,32:544]).T
        error=float(np.abs(np.abs(reconstructed)-1.).max())
        check(error<.00001)
        bits=np.ascontiguousarray(reconstructed>0)
        # Side information is never used to form the signs.
        check(np.array_equal(np.where(bits,1,-1),f['signs']))
    return np.packbits(bits,axis=1).tobytes(),dict(size=size,max_distance=error,sha256=PINS[size],
        scalars=int(readout.size),identical_signs=int(bits.size))
def compile_packet(d,paths,out,guard=False):
    inputs=pinned(d/'pizza_panel_input.json','c80aad812cfa9d1143dcf28c7d950e36a1895b9356d2bebda89b3f46872214f9')
    weights=pinned(d/'pizza_panel_weights.json','de060e4e71f97fdca912344c223e75d48bf2bc65b97548a49e90ba61def6b6ed')
    info=[]
    for size in PINS:
        t,report=extract(paths[size],size)
        if info:check(t==table)
        else:table=t
        info.append(report)
    signs=np.array([-1.,1.])
    f=affine_coefficients(.825+256*signs,np.full_like(signs,64),.05,1.)
    coefficients=[[float(f[k][i])for k in ('db','g','rb','da','ra')]for i in range(2)]
    # Neither a proposed role nor a host event sequence enters the packet.
    payload=dict(inputs=inputs,weights=weights,renew=coefficients,readout=base64.b64encode(table).decode('ascii'))
    if guard:
        payload['source']='A'
        payload['witness']=pinned(d/'pizza_wordgate.json','8d2f4e05fda4c4ebe3d81a749e112b694efa631b0b51c47c8d0a53f60a8f1541')
    body=(json.dumps(payload,separators=(',',':'),sort_keys=True)+'\n').encode()
    order=bytes(sorted(range(216),key=lambda i:hashlib.sha256(b'dish-mix-v1'+bytes([i])).digest()))
    ref=wire(d)
    check(payload['readout']==ref['table_be']and inputs==ref['inputs'])
    for name,b in [('packet.json',body),('order.bin',order)]:
        with (out/name).open('xb')as g:g.write(b)
        print(name,sha(b),len(b))
    return dict(compilations=info,packet=sha(body),order=sha(order),coefs=coefficients,
                readout=sha(table),words=len(weights['words']),contexts=list(map(len,weights['masks'])))
