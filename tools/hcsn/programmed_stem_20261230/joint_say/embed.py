"""Embed the same rendering weights in the physical EPC6 lineage. No speech inputs."""
from pathlib import Path
import sys,json,base64,zlib
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from capsule import START,END,HEADER,NAMES,sha,pack,unwrap,require
from chosen import voice


def describe(unit,ids):
    # Store resolved trajectories, not pre-generated waveforms or transcripts.
    return dict(poles=unit.ph.tolist(),weights=[getattr(unit,k) for k in NAMES],
        phones={str(i):unit.steps([i])[1:-1] for i in ids})


def overlay(page):
    e=voice(page)
    data=dict(candidate=describe(e.speech,range(11)),status=describe(e.status,(12,13)))
    raw=json.dumps(data,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
    body=zlib.compress(raw,9)
    packet=HEADER.pack(b'SAV1',len(body),len(raw),bytes.fromhex(sha(body)))+body
    require(len(packet)<=END-START)
    return packet


def prepare(source,folder,out):
    sys.path.insert(0,str(D.parent/'joint_emit'))
    from network import remodel,CLOCK,PIN,K,project
    (obj,hashes)=remodel(folder)
    m,b,q,inv,c=obj
    prior=PIN['versions'][1]
    page=b[37].ravel()
    original=page.copy()
    packet=overlay(source)
    require(len(packet)<=END-START and not page[START*8:END*8].any())
    page[START*8:START*8+len(packet)*8]=np.unpackbits(np.frombuffer(packet,'u1'),bitorder='little')
    m.update(edition='sav1',parent_target=prior['target'],target=K.sha(b),adapter='direct-bank-10-sav1')
    matrix,values=project(obj,None,37)
    recovered=(values>0).astype('u1').ravel()
    require(np.array_equal(recovered,page))
    dec=unwrap(pack(recovered.tobytes()))
    require(set(dec)=={'candidate','status'})
    hashes['blocks.37.out.weight']=K.sha(matrix)
    before=np.frombuffer((folder/'6.f32').read_bytes(),'<f4').reshape(matrix.shape)
    changes=matrix!=before
    masked=recovered.copy()
    masked[START*8:END*8]=0
    require(np.array_equal(masked,original))
    rec=dict(matrix=K.sha(matrix),page=K.sha(page),target=K.sha(b),parent=prior['target'],
        old_matrix=K.sha(before),old_page=K.sha(original),clock=CLOCK['page'],
        sha256=sha(packet),start=START,stop=START+len(packet),bytes=len(packet),
        bits=int((original!=page).sum()),columns=int(changes.any(0).sum()),
        scalars=int(changes.sum()),norm=float(np.linalg.norm(matrix.astype('f8')-before)),
        minimum=float(np.abs(values).min()),scores=K.sha(values))
    out.mkdir()
    with (out/'sav1.f32').open('xb') as f:f.write(matrix.tobytes())
    with (out/'SAV1.json').open('x') as f:f.write(json.dumps(rec,sort_keys=True,indent=1)+'\n')
    with (out/'SAV1.b64').open('wb') as f:f.write(base64.b64encode(packet)+b'\n')
    print(json.dumps(rec,sort_keys=True),flush=True)


if __name__=='__main__':prepare(*map(Path,sys.argv[1:]))
