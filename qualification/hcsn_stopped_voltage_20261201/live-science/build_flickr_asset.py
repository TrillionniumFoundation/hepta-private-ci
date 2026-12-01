"""Rebuild the small lossless Flickr test-photo R@10 extract from the twelve sealed npz arrays, stdlib only."""
from pathlib import Path
import ast,base64,gzip,hashlib,json,struct,sys,zipfile

SEAL='7013dd1640e1d417f37758600975f71770cefe8815b9ff341d638368f0ea1521'
ROLES=('it','ti','ia','ai','at','ta')

def build(root,dest):
    raw=(root/'VERIFIED.json').read_bytes();assert hashlib.sha256(raw).hexdigest()==SEAL
    metrics=json.loads(raw)['metrics'];out={}
    for seed in (1543,1559,1571):
        for arm in ('full','noprice','lif','attention'):
            k=f'{seed}-{arm}';fp=root/k/'held-s6120.npz';h=hashlib.sha256(fp.read_bytes()).hexdigest();assert h==metrics[k+'/s6120']['array_sha256']
            with zipfile.ZipFile(fp) as z:
                arr={}
                for role in ROLES:
                    buf=z.read(role+'.npy');assert buf[:8]==b'\x93NUMPY\x01\x00';end=10+int.from_bytes(buf[8:10],'little');hdr=ast.literal_eval(buf[10:end].decode('ascii').strip())
                    assert hdr=={'descr':'<f8','fortran_order':False,'shape':(1000,4)}
                    vals=[r[1] for r in struct.iter_unpack('<dddd',buf[end:])];quant=bytes(round(x*5) for x in vals);assert len(quant)==1000 and all(v==n/5 for v,n in zip(vals,quant))
                    arr[role]=base64.b64encode(quant).decode()
                out[k]={'array_sha256':h,'r10_fifths':arr}
    payload=json.dumps({'verification_sha256':SEAL,'arms':out},sort_keys=True,separators=(',',':')).encode();dest.write_bytes(gzip.compress(payload,mtime=0))
    print(hashlib.sha256(dest.read_bytes()).hexdigest())
if __name__=='__main__':build(Path(sys.argv[1]),Path(sys.argv[2]))
