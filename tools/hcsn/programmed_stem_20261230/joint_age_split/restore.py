"""Decode edited matrices from non-executable data. No CDF, no refit."""
import json,zlib,struct,sys,base64,hashlib
from pathlib import Path

def require(ok):
    if not ok:raise ValueError("archive mismatch")

def restore(folder,store=None):
    if store is not None:store.mkdir(exist_ok=False)
    parents=json.loads((folder.parent/'joint_renewal/Q48.json').read_bytes())
    info=json.loads((folder/'RESULTS.json').read_bytes())
    names=set()
    for c in info['cases']:
        key=c['key']
        name=key.split('_',1)[1]
        require(name in parents and key in {p+'_'+name for p in ('moment','half')} and key not in names)
        names.add(key)
        b=bytearray(zlib.decompress(base64.b64decode(parents[name],validate=True)))
        require(hashlib.sha256(b).hexdigest()==c['source'])
        L=int(key[-1]);n=8*L+4;m=n+L+1
        require(len(b)==c['bytes']==8*m*(m+1) and len(c['R0_R1'])==n)
        for j,(x,y) in enumerate(c['R0_R1']):
            pos=8*(j*m+n)
            require(struct.unpack_from('<QQ',b,pos)==(x+y,0))
            require(struct.unpack_from('<Q',b,8*(m*m+j))[0]==x+y)
            struct.pack_into('<QQ',b,pos,x,y)
        require(hashlib.sha256(b).hexdigest()==c['field'])
        for i in range(m):require(sum(struct.unpack_from('<'+'Q'*m,b,i*m*8))==1<<48)
        if store is not None:
            with (store/(key+'.q48')).open('xb') as f:f.write(b)
        print(key,len(b),c['field'])
    require(len(names)==12)

if __name__=='__main__':
    restore(Path(__file__).resolve().parent,Path(sys.argv[1]) if len(sys.argv)>1 else None)
