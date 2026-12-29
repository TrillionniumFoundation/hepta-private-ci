"""Add a one-file update to the verified C trial without overwriting earlier results."""
from hashlib import sha256
from pathlib import Path
import argparse
import base64
import json
import sys
import zlib
import turns
import candidate
import port
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'d'))
import catalog

ENTRY=r'''
def switch(dst):
    version=identity(dst)
    require(version in (OLDTRIAL,CANDIDATE),"unexpected trial tree")
    data={p:base64.b64decode(v,validate=True) for p,v in json.loads(
        lzma.decompress(base64.b64decode(PAYLOAD,validate=True))).items()}
    require({p:hashlib.sha256(s).hexdigest() for p,s in data.items()}==EXTRA,"wrong extra")
    delta=zlib.decompress(base64.b64decode(COMPRESSED,validate=True))
    require(hashlib.sha256(delta).hexdigest()==DIFF,"wrong trial patch")
    if version==OLDTRIAL:
        git(dst,"apply","--check","--index","-",stdin=delta)
    extra(dst,data)
    if version==OLDTRIAL:
        git(dst,"apply","--index","-",stdin=delta)
    require(identity(dst)==CANDIDATE,"source mismatch after apply")
    return dict(previous=version,source=CANDIDATE,extra=EXTRA,patch=DIFF,
                root_references=scan(dst),qualified=False)

if __name__=="__main__":
    os.umask(0o077)
    dst=Path(sys.argv[2]).resolve()
    if sys.argv[1]=="apply":
        record=switch(dst)
    elif sys.argv[1] in ("check","tests"):
        require(identity(dst)==CANDIDATE,"apply first")
        extra(dst)
        record=check(dst,sys.argv[1]=="tests")
        extra(dst)
        require(identity(dst)==CANDIDATE,"sources changed")
    else:
        raise SystemExit("apply NEW or check NEW or tests NEW")
    print(json.dumps(record,sort_keys=True),flush=True)
    sys.exit(record.get("exit",0))
'''

def driver(latest,previous,pin,delta,label):
    src=catalog.build(latest).decode()
    src=src[:src.index('def add_root(dst):')]
    if sha256(delta).hexdigest()!=pin['after_'+previous]:
        raise ValueError('patch differs')
    old=json.loads((HERE.parent/previous/(previous.upper()+'.json')).read_bytes())['candidate_tree']
    src=port.once(src,'CANDIDATE = "a1fbd3eeb9e3ca77106635799b10ad541c01bb4c"',
        'OLDTRIAL = '+repr(old)+'\nCANDIDATE = '+repr(pin['candidate_tree']))
    src=port.once(src,'def check(dst):','def check(dst,tests=False):')
    src=port.once(src,'    print(json.dumps(dict(check_start=','    if tests:args.append("--tests")\n    print(json.dumps(dict(check_start=')
    src=port.once(src,"log=dst/'check_c2.log'","log=dst/('check_"+label+"_tests.log' if tests else 'check_"+label+".log')")
    src+='\nDIFF='+repr(sha256(delta).hexdigest())+'\nCOMPRESSED='+repr(base64.b64encode(zlib.compress(delta,9)).decode())+'\n'+ENTRY
    compile(src,'review','exec')
    return src.encode()

def build(roots):
    src=candidate.load(roots)
    before=candidate.patch(src)
    out=turns.change(src)
    delta=port.render(before,{p:v for p,v in out.items() if before.get(p)!=v}).encode()
    sig=json.loads((HERE/'F.json').read_bytes())
    if {p:port.blob(t.encode()) for p,t in out.items()}!=sig['git_blobs']:
        raise ValueError('source changed')
    return driver(roots['latest'],'c',sig,delta,'f')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in [*port.REVISIONS,'latest']:p.add_argument(k,type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    script=build({k:getattr(a,k) for k in [*port.REVISIONS,'latest']})
    with a.output.open('xb') as f:f.write(script)
    print(len(script),sha256(script).hexdigest())
