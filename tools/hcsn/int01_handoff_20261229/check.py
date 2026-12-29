"""Recompute all gate outcomes from the raw local subprocess transcripts and verify the Rust receipt."""
import argparse
from pathlib import Path
import json
import struct
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from issue import material,digest,require,OUT
from capture import evidence,gate

JOB='324745375163d482c55ce2552f62f11e5665d5f8b4a73c9c46c65522a9328f9b'


def trunc(n,d):
    return abs(n)//d*(-1 if n<0 else 1)


def ref(req):
    x=int.from_bytes(req[:16],'big',signed=True)
    d,t,e=struct.unpack('>qQQ',req[16:])
    require(abs(x)<=1<<64 and abs(d)<=1<<27 and 1<=t<=86400000000 and e>0,'domain')
    y=trunc(t*x+e*d*(1<<37),t+e)
    return y,trunc(y,1<<37)


def check(repo,source):
    script,pins=material(repo,source)
    require(digest(script)==JOB,'released source job')
    receipt=json.loads((OUT/'RUST.json').read_text())
    wire=evidence(repo)
    heads={}
    idx=0
    accepted=failed=partial=fullerr=fractional=0
    output=bytearray()
    while idx<len(wire):
        size,part,seq,rc,n=struct.unpack_from('>BBBBH',wire,idx)
        req=wire[idx+6:idx+326]
        reply=wire[idx+326:idx+326+n]
        idx+=326+n
        state=gate(reply,rc)
        previous=tuple(int.from_bytes(req[j:j+16],'big',signed=True) for j in range(0,320,40))
        stream=size,part
        if stream not in heads:
            require(seq==2 and all(x%(1<<37)==0 for x in previous),'first frame')
            heads[stream]=(1,previous)
        require(heads[stream]==(seq-1,previous),'continuity')
        if state is None:
            failed+=1
            partial+=int(0<n<192)
            fullerr+=int(n==192)
            continue
        fractional+=sum(int(x%(1<<37)!=0) for x in previous)
        expected=tuple(ref(req[j:j+40]) for j in range(0,320,40))
        require(expected==state and len(state)==8,'committed values')
        heads[stream]=(seq,tuple(pair[0] for pair in state))
        accepted+=1
        output.extend(reply)
    require(idx==len(wire) and len(heads)==6 and all(seq==3 for seq,_ in heads.values()),'terminal frontier')
    counts=[accepted,failed,partial,fullerr,accepted*192,accepted*128,accepted*64,accepted*7,fractional]
    require(receipt['compiler'].startswith('rustc ') and receipt==dict(pins,compiler=receipt['compiler'],
        counts=counts,returned_bytes=len(output),received_bytes=len(wire),status=0),'desktop receipt')
    require(digest(output)==pins['committed_sha256'] and counts==[12,15,1,1,2304,1536,768,84,48],'commit evidence')
    return dict(job=JOB,receivers=len(heads),accepted=accepted,local_failures=failed,
                additional_rust_rejections=sum(counts[4:8]),fractional_prior=fractional,
                committed_digest=digest(output),full_owner=False,persistent_commit=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('source',type=Path)
    args=p.parse_args()
    print(json.dumps(check(args.repo,args.source),sort_keys=True))
