"""Apply or reverse the 31-rank edit on one FP32 array. Never update in place."""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def replay(source,dest,reverse=False):
    profile=json.loads((HERE/'field_preserve_exact.json').read_text())['artifact']
    packet=json.loads((HERE/'field_column_delta.json').read_text())
    require(profile['parent']==packet['parent']==digest((HERE/'weights/0.1B.json').read_bytes()),'parent')
    require(packet['tensor']=='blocks.23.out.weight' and packet['scale']==2**24,'edit scope')
    ids=[profile['original_w_sha256'],profile['edited_w_sha256']]
    if reverse:
        ids.reverse()
    x=np.load(source,allow_pickle=False)
    require(x.shape==(1024,1024) and x.dtype=='<f4' and digest(x.tobytes())==ids[0],'old tensor')
    table=np.asarray(packet['offsets'])
    index=np.asarray(packet['groups'])
    require(table.shape==(32,1024) and index.shape==(1024,) and
            table.dtype.kind=='i' and index.dtype.kind=='i' and index.min()==0 and index.max()==31 and
            table.min()>=-1024 and table.max()<=1024 and np.all(table.sum(axis=0)==0),'integer field')
    offsets=table[index]*(-1 if reverse else 1)
    scale=packet['scale']
    y=(x.astype('f8')+offsets/scale).astype('<f4')
    require(np.array_equal(y.astype('f8')-x,offsets/scale),'storage roundoff')
    require(np.array_equal(np.rint(y.astype('f8')*scale)-np.rint(x.astype('f8')*scale),offsets),'grid')
    require(digest(y.tobytes())==ids[1],'new tensor')
    with dest.open('xb') as stream:
        np.save(stream,y,allow_pickle=False)
    require(digest(np.load(dest,allow_pickle=False).tobytes())==ids[1],'reread')
    return dict(reverse=reverse,before=ids[0],after=ids[1],changed=int(np.count_nonzero(offsets)))


def exercise(parent):
    with TemporaryDirectory() as temp:
        folder=Path(temp)
        child=folder/'out.npy'
        restored=folder/'restored.npy'
        before=digest(parent.read_bytes())
        write=replay(parent,child)
        undo=replay(child,restored,True)
        bad=folder/'invalid.npy'
        refused=0
        for p,reverse in [(child,False),(parent,True)]:
            try:
                replay(p,bad,reverse)
            except ValueError as e:
                require(str(e)=='old tensor' and not bad.exists(),'wrong gate')
                refused+=1
        try:
            replay(parent,child)
        except FileExistsError:
            refused+=1
        require(refused==3,'duplicate edit or output')
        require(before==digest(parent.read_bytes())==digest(restored.read_bytes()),'parent not restored')
        return dict(write=write,undo=undo,parent_file_sha256=before,
                    edited_file_sha256=digest(child.read_bytes()),byte_restored=True,negative_cases=refused,
                    packet_sha256=digest((HERE/'field_column_delta.json').read_bytes()),activated=False)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('--output',type=Path)
    p.add_argument('--undo',action='store_true')
    a=p.parse_args()
    if a.undo and not a.output:
        p.error('reversal requires a new output file')
    print(json.dumps(replay(a.source,a.output,a.undo) if a.output else exercise(a.source),indent=2))
