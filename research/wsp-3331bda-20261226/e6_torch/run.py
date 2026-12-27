"""Separate proposal sealing from previously unseen benchmark generation."""
import argparse
import json
import base64
from pathlib import Path
import time
import prepare
from prepare import HERE,pack,sha,check
import serve
import verify
WIDTH=54000

def fingerprints():
    files=prepare.sources()
    for name in ['run.py','verify.py','serve.py','cert.py','CERT.md']:
        files['e6_torch/'+name]=sha((HERE/name).read_bytes())
    files['reproduction/wsp4vla.py']=sha((HERE.parent/'reproduction/wsp4vla.py').read_bytes())
    return files

def parts(raw):
    for k,start in enumerate(range(0,len(raw),WIDTH)):
        # Each JSON part is a base85 string plus a new line, no executable code.
        name='slices_%02d.json'%k
        yield name,pack(base64.b85encode(raw[start:start+WIDTH]).decode('ascii'))+b'\n'

def put(path,data):
    check(len(data)<75000,'size cap')
    with path.open('xb') as f:
        f.write(data)

def seal(folder,path,digest,source):
    raw=path.read_bytes()
    check(sha(raw)==digest,'runtime digest')
    manifest=json.loads(source.read_bytes())
    check(manifest['files']==prepare.sources() and manifest['arrays']==prepare.train.PIN and
          manifest['model']==prepare.e.PIN,'not the sealed program')
    actors,record=verify.verify(raw)
    check(record['torch']['input']==manifest['arrays'],'training input')
    record.update(files=fingerprints(),upload=manifest,parts={name:sha(b) for name,b in parts(raw)})
    for name,data in parts(raw):
        put(folder/name,data)
    out=pack(record)+b'\n'
    put(folder/'seal.json',out)
    return sha(out)

def load(folder):
    raw=(folder/'seal.json').read_bytes()
    receipt=json.loads(raw)
    check(receipt['files']==fingerprints(),'different local program')
    data=[]
    for i,(name,digest) in enumerate(sorted(receipt['parts'].items())):
        check(name=='slices_%02d.json'%i,'part order')
        b=(folder/name).read_bytes()
        check(sha(b)==digest,'part mismatch')
        data.append(base64.b85decode(json.loads(b)))
    joined=b''.join(data)
    check(sha(joined)==receipt['output'],'result.npz mismatch')
    return raw,receipt,joined

def score(folder,repeat=False,dev=False):
    raw,receipt,joined=load(folder)
    actors,recheck=verify.verify(joined)
    check(pack(recheck)==pack({k:receipt[k] for k in recheck}),'host checks')
    if dev:
        value=serve.run(actors,seed=prepare.e.TRAIN,n=4,blocks=2)
    else:
        value=serve.run(actors)
    result=pack(dict(value,seal=sha(raw)))+b'\n'
    if not dev:
        path=folder/'results.json'
        if repeat:
            check(path.read_bytes()==result,'nonreproducible evaluation')
        else:
            put(path,result)
    return sha(result),len(result)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['seal','score','verify','dev','unpack'])
    parser.add_argument('--dir',type=Path,default=HERE)
    parser.add_argument('--manifest',type=Path,default=HERE/'transfer/input.json')
    parser.add_argument('--npz',type=Path,default=HERE/'transfer/result.npz')
    parser.add_argument('--sha')
    args=parser.parse_args()
    t=time.process_time()
    if args.mode=='seal':
        print(seal(args.dir,args.npz,args.sha,args.manifest))
    elif args.mode=='unpack':
        raw,receipt,joined=load(args.dir)
        with args.npz.open('xb') as f:
            f.write(joined)
        print(sha(joined))
    else:
        print(score(args.dir,args.mode=='verify',args.mode=='dev'))
    print('cpu_seconds',round(time.process_time()-t,3))
