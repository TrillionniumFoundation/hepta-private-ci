"""Generate version-pinned per-model acquisition scripts from the sealed Qwen loader."""
import hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
UP=HERE.parent/'openwsp_q25'
def put(p,t):
    if p.exists():assert p.read_bytes()==t.encode()
    else:
        with p.open('x') as f:f.write(t)
def main(key):
    assert __debug__
    r,=[q for q in json.loads((HERE/'models.json').read_bytes()) if q['slug']==key]
    raw=(UP/'acquire.py').read_bytes()
    assert hashlib.sha256(raw).hexdigest()=='c2c10cf4266858f303505a0dfb59b341425a3b763aeb1a0303cfe948515fae11'
    assert r['repo'] in ['HuggingFaceTB/SmolLM2-360M-Instruct','allenai/OLMo-2-0425-1B-Instruct']
    assert all(Path(f).name==f and f.endswith(('.json','.txt','.safetensors')) for f in r['files'])
    assert len(r['rev'])==40 and int(r['rev'],16)>0
    dst=HERE/key
    dst.mkdir(mode=0o700,exist_ok=True)
    s=raw.decode()
    filetable=dict(sorted(r['files'].items(),key=lambda p:(p[0]=='model.safetensors',p[0])))
    text=(s[:s.index('REV=')]+'REV='+repr(r['rev'])+"\nROOT=Path('snapshot')\nWEIGHT='model.safetensors'\nFILES="+
        repr(filetable)+'\n'+s[s.index('def validate('):].replace('Qwen/Qwen2.5-0.5B-Instruct',r['repo']))
    put(dst/'acquire.py',text.replace('4_000_000_000','10_000_000_000'))
    print(key,r['rev'])
if __name__=='__main__':main(sys.argv[1])
