"""Read only pinned, aggregate and synthetic vectors under HIA V9. No live input."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import ModuleType

FIXTURE='fa2867f05706df4d0ecfe0ff2ea004b930cb59d566ec677cd3688ad0fd9ea335'
PROGRAM='996002563f736d997bd9e5a1b52c4d0a711485662c546e402ba421a4d58116d9'
SOURCES={'predictor_native':'53e945b7f41acd4a8426941309d8c945a6574dd0b71ad3a3d48c75b57fcda0bb',
         'dogo_native':'dd3d98a420adc0521c48934b38807aa874efe21b4ecc092e4d9b409458d1d82c'}


def require(ok):
    if not ok:
        raise ValueError("join mismatch")


def digest(obj):
    return sha256(json.dumps(obj,separators=(',',':')).encode()).hexdigest()


def bind(root,source):
    require(all(sha256(source[k]).hexdigest()==v for k,v in SOURCES.items()))
    for key in SOURCES:
        require(key not in sys.modules)
        mod=ModuleType(key)
        sys.modules[key]=mod
        exec(compile(source[key],key+'.py','exec'),vars(mod))
    manifest=(root/'hia-vm-sources.sha256').read_bytes()
    require(sha256(manifest).hexdigest()==mod.MANIFEST)
    pins=[line.split('  ') for line in manifest.decode().splitlines()]
    require(len(pins)==26 and all(sha256((root/k).read_bytes()).hexdigest()==v for v,k in pins))
    for k in list(os.environ):
        if k.startswith('HEPTA_HIA_'):
            del os.environ[k]
    sys.path.insert(0,str(root))
    from hepta import hia_program as vm
    raw=json.dumps(mod.graph(),sort_keys=True,separators=(',',':')).encode()
    p=vm.verify_program(raw)
    require(len(raw)==21161 and p.canonical_bytes==raw and p.sha256==PROGRAM)
    return p,vm


def run(root,source,data):
    require(digest(data)==FIXTURE)
    p,vm=bind(Path(root).resolve(),source)
    transcript=[]
    samples=[]
    receipts={}
    for i,v in enumerate(data['valid']):
        r=vm.execute_program(p,'step',v,max_steps=1000)
        require(r['status']=='returned' and r['steps']==212 and r['word_bits']==64 and
                r['program_sha256']==PROGRAM)
        u,e,q,past,c,a,f,d,*z=v
        b=sum(past>=x for x in [2,5,8])
        local=z[b*3:b*3+3]
        n,m=sum(z),sum(local)
        den=d*(n+16)*(m+24)
        exact=[4*u+2*e+q,b,den]
        require(exact[0]==c)
        for h,k in enumerate([a,f]):
            s=sum(z[i] for i in range(12) if i%3>h)
            t=sum(local[h+1:])
            num=(k*16+d*s)*24+t*d*(n+16)
            exact.extend([num,(num<<32)//den])
        require(r['values']==exact)
        raw=r['values']
        q32=[max(1,raw[4]),max(1,raw[6])]
        require(0<q32[1]<=q32[0]<1<<32)
        for h in [0,1]:
            require(abs(q32[h]*den-(exact[3+2*h]<<32))<den)
        transcript.append([v,raw,q32])
        if i>=320:
            samples.append([raw,q32])
            receipts[str(i-320)]={k:r[k] for k in ('program_sha256','status','steps','word_bits','values')}
    for v in data['invalid']:
        try:
            vm.execute_program(p,'step',v,max_steps=1000)
        except Exception as e:
            require(getattr(e,'code',None)=='bounds')
            transcript.append([v,'bounds'])
        else:
            raise AssertionError('missing rejection')
    require(len(transcript)==336)
    changed=sum(a!=b for i in range(160)
                for a,b in zip(transcript[i][2],transcript[160+i][2],strict=True))
    print(json.dumps(dict(graph=PROGRAM,valid=len(data['valid']),invalid=len(data['invalid']),
        successful_steps=len(data['valid'])*212,live_donor_changes=changed,
        physical_aggregate_rows=160,fixture=FIXTURE,trace=digest(transcript),
        probes=samples,receipts=receipts,real_text=False,full_network=False,qualified=False),sort_keys=True))


if __name__=='__main__':
    here=Path(__file__).resolve().parent
    run(sys.argv[1],{k:(here/(k+'.py')).read_bytes() for k in SOURCES},json.load(sys.stdin))
