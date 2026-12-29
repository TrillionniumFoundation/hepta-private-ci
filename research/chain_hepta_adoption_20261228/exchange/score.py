"""Validate returned classifier output against a predeclared held panel."""
import sys,json,struct,tempfile,base64,os
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'cold_handoff'))
from handoff import h,read,need
def score(model,reader,windows):
    src=model.read_bytes()
    need(len(src)==11164,'weight file')
    dense=src[:144]+struct.pack('<2755d',*struct.unpack('<2755f',src[144:]))
    with np.load(windows,allow_pickle=False)as z:
        m=(z['g']-1)//2==2
        x=z['x'][m].astype('<f4')
        y=z['y'][m].astype('<i8')
    need(h(x.tobytes())=='deb106549429f9204541c31fd51833f540b1ea8857ddb6a328147117a3322382','windows')
    need(h(reader.read_bytes())=='ae3e9d5243c51d2942b4a2e014203665ef7f15ce0b64be0352271d21811d9668','reader')
    with tempfile.TemporaryDirectory(dir='/dev/shm')as tmp:
        folder=Path(tmp)
        (folder/'dense').write_bytes(dense)
        x.tofile(folder/'windows')
        pred,data=read(reader,folder/'dense',folder/'windows',len(x))
    return dict(packed=h(src),expanded=h(dense),raw=h(x.tobytes()),hits=int((pred==y).sum()),
                first_hit=int(np.flatnonzero(pred==y)[0]),trial=data)
if __name__=='__main__':print(json.dumps(score(*map(Path,sys.argv[1:])),sort_keys=True))
