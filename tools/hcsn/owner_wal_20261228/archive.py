"""Read only frozen public evidence and the fourteen physical 0.1B head tensors."""
from pathlib import Path
import argparse
import base64
import json
import math
import struct
import zlib

from oracle import Q, Z, require, transition, channels, project, raw_digest, identity, configuration, header

HERE=Path(__file__).resolve().parent


def read(path, expected):
    raw=path.read_bytes()
    require(raw_digest(raw).hex()==expected,path.name)
    return raw


def physical(folder,size="0.1B"):
    import numpy as np
    root=folder/size
    pins={'0.1B':'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
          '0.5B':'d28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
          '1B':'e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9'}
    meta=json.loads(read(root/'manifest.json',pins[size]))
    heads=[]
    for t in meta['tensors'][-14:]:
        require(t['name'].startswith('heads.') and len(t['chunks'])==1,'head layout')
        one=t['chunks'][0]
        read(root/one['file'],one['sha256'])
        raw=np.load(root/one['file'],allow_pickle=False).tobytes()
        require(raw_digest(raw).hex()==t['payload_sha256'],'head')
        heads.append(raw)
    return b''.join(heads)


def features(y):
    def f32(x):
        return struct.unpack('<f',struct.pack('<f',x))[0]
    for t,bit in enumerate(y[:16]):
        z=[2*bit-1,t%3-1,2*(t%2)-1,int(t%5==0)]
        v=z+list(map(abs,z))+[(3*t+7*i)%17/16 for i in range(4)]
        v+=[int(t%7!=0 and (t+i)%3!=0) for i in range(4)]
        yield [round(x*Q) for x in v+[f32(math.sqrt(1-a*a)) for a in v]]


def archive(repo,models,journal_pins=None,size="0.1B"):
    h=repo/'research'
    heads=physical(models,size)
    digest=raw_digest(heads)
    if size=='0.1B':
        raw=read(h/'hcsn_owner_tick_20261228/small.jsonl',
            '81ece5ef0c6125304b22883cfbe33d2e013a2cbce4d9b724ca0e9544612b220b')
    else:
        raw=read(h/'hcsn_owner_tick_20261228/large.jsonl',
            '9b1cc1ea8ecaf2503af0d4a556d978bcf42ab06d37949a6e9b8a5b5bb70d07e5')
    fact,=[t for t in map(json.loads,raw.splitlines()) if t['size']==size]
    role=read(h/'hcsn_role_contract_20261228/logits.jsonl',
        '5af93551852d1e862d148b86fa30220f03fcc268a8c0c384c39990e29b96b268')
    logits,=[t for t in map(json.loads,role.splitlines()) if t['size']==size]
    panel=json.loads(read(h/'hcsn_brier_guard_20261228/reserve/panel.json',
        'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'))
    x=list(features(panel[0]['y']))
    require(raw_digest(*(struct.pack('<32q',*q) for q in x)).hex()==fact['inputs']==logits['inputs'],'input')
    require(fact['weights']==logits['weight'],'weights')
    require(identity(bytes.fromhex(fact['weights']),digest,bytes.fromhex(fact['binary'])).hex()==fact['identity'],'identity')
    all_scores=zlib.decompress(base64.b64decode(logits['raw']))
    require(raw_digest(all_scores).hex()==fact['logit_sha256'],'readout archive')
    journal=header(configuration(digest))
    prior=None
    predictions=[]
    checks=[]
    for n,(q,s,actual) in enumerate(zip(x,struct.iter_unpack('<28q',all_scores),fact['ticks'],strict=True),1):
        predictions.append(struct.pack('<8q',*(prior['forecast'] if prior else [0]*8)))
        prior=transition(digest,n,q,list(s),prior)
        require(prior['after'].hex()==actual['checkpoint'],'checkpoint '+str(n))
        require(prior['activation'].hex()==actual['activation'] and prior['error']==actual['error'],'sparse receipt')
        journal+=prior['frame']
        checks.append(prior['after'].hex())
        if journal_pins is not None:
            journal_pins.append(raw_digest(journal).hex())
    require(len(checks)==fact['forwards']==16 and fact['comparisons']==16*28
            and fact['authority']==0 and fact['abstain']==16,'owner scope')
    require(raw_digest(*predictions).hex()==fact['prediction_sha256'],'delayed inputs')
    return dict(weights=fact['weights'],head=digest.hex(),inputs=fact['inputs'],steps=len(checks),
                checkpoints=checks,calculated_journal=raw_digest(journal).hex(),
                calculated_bytes=len(journal),physical_journal_read=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['repo','models']:
        p.add_argument(name,type=Path)
    p.add_argument('--large',action='store_true')
    args=p.parse_args()
    if args.large:
        large={s:archive(args.repo,args.models,size=s) for s in ('0.5B','1B')}
        print(json.dumps(large,indent=2))
    else:
        print(json.dumps(archive(args.repo,args.models),indent=2))
