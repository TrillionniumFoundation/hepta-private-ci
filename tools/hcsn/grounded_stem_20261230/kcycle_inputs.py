"""Read pinned, public handwriting and speech into two discrete action suggestions per input."""
from pathlib import Path
from types import SimpleNamespace
from hashlib import md5,sha256
import sys,json,bz2,io,ast,re
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import timed_cell as t
import morph_cell as cell
import duet_source as src
import vowel_cell,receipt_audio
from star_front import need

def digest(x):
    return sha256(x).hexdigest()
def original(name,pin,functions,values=()):
    # Keep exact function bodies from the repository. Exclude unrelated score/plot imports.
    b=(HERE/name).read_bytes()
    need(digest(b)==pin,'modified dependency')
    tree=ast.parse(b,filename=name)
    tree.body=[node for node in tree.body if
        (isinstance(node,ast.FunctionDef) and node.name in functions) or
        (isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name)
         and node.targets[0].id in values)]
    need(len(tree.body)==len(functions)+len(values),'source')
    env=dict(globals(),prior=SimpleNamespace(digest=digest))
    exec(compile(tree,name,'exec'),env)
    return SimpleNamespace(**{k:env[k] for k in functions})
def usps(score=False):
    return original('morph_eval.py','8003ea5b2b4b313c61cdb9aaa2bd35d351833e1bb7dee0e2ea9a14cbb50b6d8d',
                    ['usps','targets'] if score else ['usps','inputs','usps_image'],['COUNT','UPSTREAM'])
def speech():
    return original('duet_eval.py','3d2747a88447b2ad1bd8d2a62e40a574362c0cfbc775692d07a28011e7c16e0b',['decode','read_audio'])

def image(folder,limit=None):
    h,x=usps().inputs('usps',folder)
    need(h=='a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e','input')
    out=[]
    logs=[]
    for i in range(0,len(x) if limit is None else limit,48):
        pred,_,r=cell.run(x[i:i+48])
        out+=np.stack([pred['scan_theta.full'],pred['static.full']],axis=1).astype(int).tolist()
        logs.append(r)
    return dict(image=out),dict(source=h,calls=sum(x['calls'] for x in logs),
         digest=digest(json.dumps(logs,sort_keys=True).encode()))
def audio(folder,limit=None):
    tools=speech()
    def infer(x):
        v,receipt=tools.read_audio(x)
        return [v['edited'],v['plain_dp_static']],receipt
    out=[]
    logs=[]
    for oid,_,n in src.catalog(folder)[:limit]:
        x=tools.decode(src.verify((folder/(oid+'.wav')).read_bytes(),oid,n))
        p,r=infer(x)
        out.append(p)
        logs.append(r)
    other=[]
    for word in receipt_audio.NEGATIVES:
        pcm=receipt_audio._synthesize(word,'slt')
        p,r=infer(resample_poly(np.frombuffer(pcm,dtype='<i2').astype('f8'),1,2))
        other.append(p)
        logs.append(r)
    return dict(audio=out,other=other),dict(source=src.SET,digest=digest(json.dumps(logs).encode()),
                                            invalid=logs.count('invalid'),negative=len(other))
def compact(obj):
    return (json.dumps(obj,sort_keys=True,separators=(',',':'))+'\n').encode()
def save(path,obj):
    with path.open('xb') as file:
        file.write(compact(obj))
    return digest(path.read_bytes())
def main(cmd,folder,target):
    payload,record=(image if cmd=='image' else audio)(folder)
    t.SOURCE.check()
    s=save(target,payload)
    return dict(piece=cmd,count=len(payload[cmd]),stamp=s,log=record)
if __name__=='__main__':
    cmd=sys.argv[1]
    paths=[Path(p) for p in sys.argv[2:]]
    if cmd in ['audio','image'] and len(paths)==2:
        report=main(cmd,*paths)
    elif cmd=='join' and len(paths)==4:
        r,i,a=[json.loads(p.read_bytes()) for p in paths[:3]]
        del r['receipt']
        report=dict(readout=save(paths[-1],dict(**r,**i,**a)))
    elif cmd=='truth' and len(paths)==3:
        pic,voice,out=paths
        ground=dict(image=usps(True).targets('usps',pic,'a9c0164e797d60142a50604917f0baa604f326e9a689698763793fa5d12ffc4e').tolist(),
              audio=[int(re.fullmatch(src.RULE,p).group(2)) for _,p,_ in src.catalog(voice)])
        report=dict(truth=save(out,ground))
    else:
        raise ValueError('image|audio source output, join routes images audio output, truth images audio output')
    print(json.dumps(report,sort_keys=True))
