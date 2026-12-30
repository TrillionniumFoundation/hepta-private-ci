"""Export a reusable PenDigits body. The separate evaluation packet contains coordinates only."""
import sys,struct,json,zlib,base64
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pen_forward import m,augment,trace
from phase24_run import Phase,weights,ROOT
from pen_input import features,check,sha
np=m.np
def arm(kernel,x,enabled):
    ref,pin=trace(kernel,x,enabled)
    return np.sqrt(np.maximum(.0001,ref.var(0).mean(-1))),pin
def compile_bank(kernel):
    proto,labels,base=m.write_strokes()
    payload=bytearray(b'PEN8')
    payload.extend(np.frombuffer(weights(),dtype='<i8').astype('>i8').tobytes())
    payload.extend(labels.astype('u1').tobytes())
    tracepins=[]
    for tilt in (0,-.30,.30):
        points=augment(base,tilt)
        x=points[:,:,2,:]
        d=np.diff(x,axis=1)
        direction=d/np.maximum(.1,np.linalg.norm(d,axis=2,keepdims=True))
        payload.extend(struct.pack('>dd',max(x.var(0).mean(),.0001),max(direction.var(0).mean(),.0001)))
        for mode in (True,False):
            scale,identity=arm(kernel,x,mode)
            payload.extend(scale.astype('>f8').tobytes())
            tracepins.append(identity)
        payload.extend(points.astype('>f8').tobytes())
    return bytes(payload),tracepins
def decode(file):
    packed=json.loads(file.read_bytes())
    body=zlib.decompress(base64.b64decode(packed['data'],validate=True))
    check(sha(body)==packed['sha256'] and len(body)==packed['bytes'])
    return body
def run(elf,model,source,packet):
    b,traces=compile_bank(Phase(elf))
    info=dict(schema='hepta.pen.phase24.v1',templates=262,variants=3,
              trace=traces,sha256=sha(b),bytes=len(b),weights=sha(weights()))
    if not model.exists():
        bank=dict(info,data=base64.b64encode(zlib.compress(b,9)).decode())
        with model.open('x') as f:f.write(json.dumps(bank,sort_keys=True,indent=1)+'\n')
    check(decode(model)==b)
    x=features(source,'train')
    data=x.tobytes()
    check(sha(data)=='68bf6e1cbd803ae871abfbc06c76cef5b7b89c44a5f294852fd8135d61a56f35')
    buf=b+struct.pack('>i',len(x))+data
    with packet.open('xb') as f:f.write(buf)
    return dict(program=sha(Path(__file__).read_bytes()),bank=info,rows=len(x),
        input=sha(data),packet=sha(buf),packet_bytes=len(buf))
if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
