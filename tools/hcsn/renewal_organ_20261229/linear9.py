"""An explicit functional readout for the admitted 375-key bank.
Rows are frozen directed-program positions. Columns follow activation order.
"""
from pathlib import Path
from hashlib import sha256
import json,struct,sys
PIN='a64404403e8a66a158765c05ddaa6152d66a8f80b2ae5303d2556cf80c7c0d40'
K=375
C=49
def digest(b):return sha256(b).hexdigest()
def check(x):
    if not x:raise ValueError('role matrix')
def build(source):
    raw=source.read_bytes()
    check(digest(raw)==PIN)
    tags=json.loads(raw)['program_mask']
    check(len(tags)==K and all(type(v)is int and 0<v<(1<<C)and v&(v-1)==0 for v in tags))
    payload=4*C*K
    head=dict(role=dict(dtype='F32',shape=[C,K],data_offsets=[0,payload]))
    text=json.dumps(head,sort_keys=True,separators=(',',':')).encode('ascii')
    parent=struct.pack('<Q',256)+text.ljust(256,b' ')+bytes(payload)
    edits=[]
    expected=[]
    child=bytearray(parent)
    for j,t in enumerate(tags):
        i=t.bit_length()-1
        k=K*i+j
        edits.append(dict(index=k,expected_hex='00000000',replacement_hex='0000803f'))
        child[264+4*k:268+4*k]=struct.pack('<f',1)
        expected.append(i)
    # Every combination of admitted source columns is defined by linear extension.
    for j,i in enumerate(expected):
        check(all(struct.unpack_from('<f',child,264+4*(r*K+j))[0]==(r==i)for r in range(C)))
    return parent,bytes(child),edits,expected
if __name__=='__main__':
    p,c,edits,targets=build(Path(sys.argv[1]))
    if len(sys.argv)==3:
        d=Path(sys.argv[2])
        d.mkdir(mode=0o700)
        for name,b in [('parent.safetensors',p),('role.safetensors',c)]:
            with (d/name).open('xb')as f:f.write(b)
    print(json.dumps(dict(source=PIN,parent=digest(p),child=digest(c),role_index=targets,
        bytes=len(p),columns=len(targets),unique=len(set(targets)),changes=edits),sort_keys=True,indent=1))
