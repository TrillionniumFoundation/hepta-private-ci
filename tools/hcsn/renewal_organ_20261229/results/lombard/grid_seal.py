"""Generate private predictions without computing target indices. Never prints scores or per-row values."""
from pathlib import Path
import numpy as np
import json,hashlib,os,sys
from grid_stem import load_core
from grid_model import read,predict,sha,NAMES
from grid_source import front_source
from grid_acquire import validate,FILES,name
from grid_extract import extract

WEIGHTS='021f469a86d9373ac4b5fc75207eb7c012053ad8ec1404a24f35f0008a154943'
OUTPUTS='c560d3d56afca0c0acb414a7557ad97b05b784825659334ca76f8ebf9a59ecf0'
ARCHIVES=dict(alignment='2205fa509c74c9d5d74ece299af7da530d76f651e38391d2b364a7417b0d6309',
   json='1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6',
   audio='e36707602fdbeaa2e2284acb29bba883261d5e86857f694ac40cbb56cdcc5e10',
   front='8c7ff24dffd5acb3b8cd1dceb4bd33463b82b797f66a8ed092ad681a9ffb6313')
def verified(d,k):
    if validate(d/name(k),*FILES[k])['sha256']!=ARCHIVES[k]:raise ValueError('archive')
def pinned(p,id):
    b=Path(p).read_bytes()
    if sha(b)!=id:raise ValueError('file identity')
    return b
def fingerprint(z):
    h=hashlib.sha256()
    for n in sorted(z):
        a=np.ascontiguousarray(z[n])
        if a.dtype.hasobject:raise ValueError('objects')
        h.update(json.dumps([n,a.dtype.str,list(a.shape)],separators=(',',':')).encode()+b'\0')
        h.update(a.tobytes())
    return h.hexdigest()
def seal(src,stem,weight_file,emission_file,dest):
    os.umask(0o077)
    dest.mkdir(mode=0o700)
    w=read(pinned(weight_file,WEIGHTS))
    packets=json.loads(pinned(emission_file,OUTPUTS))
    records=dict(schema=1,weights=WEIGHTS,emission=OUTPUTS,archives=ARCHIVES,columns=list(NAMES),partitions={})
    core=load_core(stem)
    for k in ('json','alignment','audio'):verified(src,k)
    f=front_source(src)
    if isinstance(f,Path):verified(src,'front')
    elif hashlib.sha256(f.getbuffer()).hexdigest()!=ARCHIVES['front']:raise ValueError('front identity')
    people=set();n=0
    for part in ('hold0','hold1'):
        x,blank,quality=extract(src,f,part,progress=True)
        if not np.all(blank[:,2]==-1):raise ValueError('label boundary')
        speakers=set(blank[:,0].tolist())
        if people&speakers or any(i%5!=int(part[-1])for i in speakers):raise ValueError('groups')
        people.update(speakers);n+=len(blank)
        bundle=predict(core,w,x)
        bundle['emitted']=np.array(packets['emitted'],dtype=np.int8)
        p=dest/(part+'.npz')
        with p.open('xb')as stream:np.savez(stream,**bundle)
        records['partitions'][part]=dict(order=sha(blank[:,:2].tobytes()),source_features=fingerprint(x),
            predictions=fingerprint(bundle),quality=quality)
        del x,bundle,blank
        print('sealed',part,flush=True)
    if len(people)!=21 or n!=2100:raise ValueError('unexpected cohort')
    raw=json.dumps(records,indent=1,sort_keys=True)+'\n'
    (dest/'seal.json').open('xb').write(raw.encode())
    print('seal.json',sha(raw.encode()),flush=True)
if __name__=='__main__':
    seal(*map(Path,sys.argv[1:]))
