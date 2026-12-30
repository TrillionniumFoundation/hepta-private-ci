"""Freeze admitted context weights and directed program masks.
One column per admitted unlabelled row, no calibration label or query identifier.
A key stores only the two aligned surroundings; middle frames are discarded.
"""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import numpy as np
import json,sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE/'results/gatefive'))
from fifth_gate import certify_fifth
from film_fifth import read_input,TEST,NQUERY
from film_ear import check,file,dump
from film_enroll import views,MODES
from film_seek import frames
from film_context import Context,geometry
from theta20_native import Native
SEAL='ba177529362a2dea9251339073e3407388c709cbc24fe5844bf57321fe1dcc52'
LOC='f660980c543a84ea106f466663a70e96177d626461b7e04f3288b86fb50c2d5d'
CALI='d566b8312f194456bb48fdb6b8ba93afb82a46e5922995da059aa3dad519d36a'
COUNTS='9703c80642d02207e6a25d1eebf19a7275e617a48fee0d1eeb1f5dc3fcd16ae3'
CANDIDATE='3065852720876c0ce889a091814cf289f7b0f2c23c216683b4bf65e848f3fc8d'
RULE='5fe652059161a2be210a259eb816bbf3349b013ac3d2a7b14369b7c319ba6dcb'
def fixed(p,pin):
    check(file(p)==pin,'identity')
    return json.loads(p.read_bytes())
def accept(folder,draw,counts):
    import fifth_gate
    check(file(Path(fifth_gate.__file__))==RULE,'certificate source')
    capture=fixed(folder/'seal.json',SEAL)
    check(capture['test']==TEST and capture['program']==CANDIDATE,'proposal')
    data={}
    for k in ('subjects','segments','relations','answers'):
        f=folder/(k+'.jsonl')
        check(capture['files'][k]==dict(name=f.name,sha256=file(f)),'proposal file')
        data[k]=[json.loads(x)for x in f.read_bytes().splitlines()]
        check(len(data[k])==NQUERY,'length')
    parts=data['segments']
    refs=fixed(draw,CALI)
    chk=fixed(counts,COUNTS)
    check(set(chk)==set('0123') and sorted(set(refs))==refs,'draw')
    check(all(type(i)is int and 0<=i<4 for i in parts),'partition')
    check([parts.count(i)for i in range(4)]==[768,384,192,192],'sizes')
    order=sorted(range(NQUERY),key=lambda i:parts[i])
    receipt=certify_fifth(order,refs,[chk[str(i)]for i in range(4)])
    use=receipt.pop('accepted_ids')
    check(not set(use)&set(refs) and len(set(use))==len(use),'leak')
    loc=fixed(folder/'locations.json',LOC)
    check(all(len(loc[k])==NQUERY for k in ('start','end')),'alignment')
    return receipt, use, data, loc
def crop(clips,begin,end):
    vec,offset=frames(clips,2)
    cuts=geometry(offset,(begin[:,None],end[:,None]),2,2)
    data=[]
    ranges=[]
    now=0
    for l,a,b,r in cuts.tolist():
        check(0<=l<=a<=b<=r<=len(vec),'bound')
        ranges.append((now,now+a-l,now+a-l,now+a-l+r-b))
        data.extend((vec[l:a],vec[b:r]))
        now+=a-l+r-b
    data=np.ascontiguousarray(np.concatenate(data),dtype='<f4')
    check(len(data)==now and np.isfinite(data).all()and np.abs(data).max()<1.0001,'weights')
    weights=np.rint(data.clip(-1,1).astype('f8')*32767).astype('<i2')
    residual=np.abs(data.astype('f8')-weights.astype('f8')/32767)
    check(residual.max()<=1/65534,'quantize')
    return weights,np.asarray(ranges,dtype='<i4'),float(residual.max())
def prepare(test,folder,draw,counts,theta,out):
    start=time.monotonic()
    proof,use,raw,loc=accept(folder,draw,counts)
    check(not out.exists(),'fresh')
    out.mkdir(mode=0o700)
    record=dict(source=file(Path(__file__)),test=TEST,seal=SEAL,locations=LOC,calibration=CALI,
                counts=COUNTS,rule=RULE,decision=proof,write=bool(use))
    if not use:return record
    sounds=read_input(test)
    ids=np.asarray(use,dtype='<i4')
    native=Native(theta)
    obs=views(native,[sounds[i]for i in use])
    packet=dict(routes=np.asarray([raw['relations'][i]for i in use],dtype='S3'),
                groups=np.asarray([raw['segments'][i]for i in use],dtype='u1'))
    check(all(1<=len(raw['relations'][i])<=3 for i in use),'program')
    cuts=[np.asarray(loc[k],dtype='<i4')[ids]for k in ('start','end')]
    errors={}
    for mode in MODES:
        w,spans,err=crop(obs[mode],*cuts)
        check('spans'not in packet or np.array_equal(packet['spans'],spans),'shared span')
        packet['spans']=spans
        packet[mode]=w
        errors[mode]=err
    # A deterministic activation order, independent of all labels and file row IDs.
    def order(i):
        l,_,_,r=packet['spans'][i]
        return sha256(packet['raw'][l:r].tobytes()+packet['routes'][i].tobytes()).digest()
    packet['order']=np.asarray(sorted(range(len(use)),key=order),dtype='<i4')
    path=out/'keys.npz'
    with path.open('xb')as f:np.savez(f,**packet)
    with np.load(path,allow_pickle=False)as z:
        check(set(packet)==set(z.files)and all(np.array_equal(z[k],v)for k,v in packet.items()),'round trip')
    record.update(keys=file(path),entries=len(use),frames=len(packet['raw']),
       integer_values=sum(packet[k].size for k in MODES),empty=int((spans[:,0]==spans[:,3]).sum()),
       bytes=path.stat().st_size,programs=len(set(packet['routes'])),max_abs=errors,
       encoder_calls=native.invocations,elapsed=time.monotonic()-start)
    return record
if __name__=='__main__':print(json.dumps(prepare(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
