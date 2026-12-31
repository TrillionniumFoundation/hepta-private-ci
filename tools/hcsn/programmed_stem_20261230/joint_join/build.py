"""Materialize two independently reversible physical readouts. No target labels in this process."""
from pathlib import Path
import json,sys,base64,hashlib,struct
import numpy as np
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(D),str(E/'joint_emit')]
from network import remodel,CLOCK,PIN,K,project
def require(v,msg='join'):
    if not v:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def decode(f):
    data=base64.b64decode(f['b64'],validate=True)
    require(sha(data)==f['sha'])
    return data
def read(path,pin):
    b=path.read_bytes()
    require(sha(b)==pin,path.name)
    return b
def source():
    switch=E/'joint_belief_patch'
    f=json.loads(read(switch/'FIELDS.json','66f8b37520dc1653c1b748d74b2259fa23f0e576621ba72e20b7390ab4c0dd26'))
    require(f['radius']==12 and f['min_protected']==21)
    templ=decode(f['templates'])
    head=b''.join(decode(f['readouts'][k]['weights']) for k in ['hcsn','ewma'])
    prior=json.loads((E/'joint_persist'/'FIELDS.json').read_bytes())['fields']
    obs=base64.b64decode(prior['observe']['f32le'],validate=True)
    require(sha(obs)==prior['observe']['sha256'])
    for j,k in enumerate(['hcsn','ewma']):
        frozen=base64.b64decode(prior[k+'_switch']['f32le'],validate=True)
        require(np.frombuffer(head,'<f4').reshape(2,2,28)[j,:,:26].tobytes()==frozen)
    red=bytes.fromhex((E/'joint_persist2'/'REDUCTION.hex').read_text().strip())
    require(red==struct.pack('<7f',1,-3,-3,-3,.25,.25,1/256))
    dmr=base64.b64decode((E/'joint_belief_hia'/'BANK.base64').read_bytes().strip(),validate=True)
    require(sha(dmr)=='ce84512424e2064b29ceca90d0b39f6aa7edbc9babb0b63cde5e33938da06188')
    say=base64.b64decode((E/'joint_say'/'SAV1.b64').read_bytes().strip(),validate=True)
    require(sha(say)=='ad768dc147b1326d4829b1affde05aa66ed764a7242cc3cd75c873faa0097cab')
    require(tuple(map(len,[head,obs,red,templ,dmr,say]))==(448,128,28,32,256,1037))
    return head+obs+red+templ+dmr,say
def encode(body,active):
    require(len(body)==892 and active in [0,1])
    # The selector only affects the 4 local template rows. Q28 stays observational.
    record=struct.pack('<4sBBBBI',b'JBA1',1,active,12,28,len(body))+body
    return record+hashlib.sha256(record).digest()
def write(p,raw):
    if p.exists():require(p.read_bytes()==raw,p.name)
    else:
        with p.open('xb') as f:f.write(raw)
def materialize(folder,sav,out):
    obj,hashes=remodel(folder)
    m,b,q,inv,c=obj
    parent=PIN['versions'][1]
    base=b[37].ravel()
    old=base.copy()
    origin=np.frombuffer((folder/'6.f32').read_bytes(),'<f4').reshape(2560,2560)
    require(not base[8*5429:].any())
    body,say=source()
    voice=json.loads((E/'joint_say'/'SAV1.json').read_bytes())
    def fill(k,data):
        base[8*k:8*(k+len(data))]=np.unpackbits(np.frombuffer(data,'u1'),bitorder='little')
    fill(6528,say)
    out.mkdir(exist_ok=True)
    w0,v=project(obj,None,37)
    require(w0.tobytes()==read(sav,voice['matrix']))
    require(np.array_equal(v>0,b[37]) and K.sha(base)==voice['page'] and K.sha(b)==voice['target'])
    voice_bits=base.copy()
    previous,prior_bits=w0,voice_bits
    proof=[]
    for on in [0,1]:
        record=encode(body,on)
        require(len(record)==936)
        fill(5504,record)
        mask=base.copy();mask[8*5504:8*6528]=0
        require(np.array_equal(mask,voice_bits))
        mask[8*6528:]=0
        require(np.array_equal(mask,old))
        m.update(edition='jba'+str(on),parent_target=(proof[-1] if on else voice)['target'],target=K.sha(b),adapter='direct-bank-10-jba')
        w,v=project(obj,None,37)
        require(np.array_equal(v>0,b[37]) and float(abs(v).min())>.9)
        d=w!=previous
        proof.append(dict(matrix=K.sha(w),page=K.sha(base),target=K.sha(b),parent=m['parent_target'],
            enabled=on,record=sha(record),record_bytes=len(record),clock=CLOCK['page'],bits=int((base!=prior_bits).sum()),
            columns=int(d.any(axis=0).sum()),scalars=int(d.sum()),norm=float(np.linalg.norm(w.astype('f8')-previous)),
            minimum=float(abs(v).min()),scores=K.sha(v)))
        write(out/(str(on)+'.f32'),w.tobytes())
        previous,prior_bits=w,base.copy()
    fill(5504,encode(body,0))
    require(project(obj,None,37)[0].tobytes()==(out/'0.f32').read_bytes())
    fill(5504,bytes(1024))
    require(project(obj,None,37)[0].tobytes()==w0.tobytes())
    fill(6528,bytes(1037))
    require(project(obj,None,37)[0].tobytes()==origin.tobytes())
    result=dict(clock=CLOCK['page'],old=parent['page'],voice=voice['page'],body=sha(body),versions=proof)
    write(out/'PINS.json',(json.dumps(result,sort_keys=True,indent=1)+'\n').encode())
    print(result,flush=True)
if __name__=='__main__':materialize(*map(Path,sys.argv[1:]))
