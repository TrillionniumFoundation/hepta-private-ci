"""Read the two isolated materializations. Export only Rust module roots and explicit source observations."""
from pathlib import Path
import base64,zlib,sys,time,json,re,os
HERE=Path(__file__).resolve().parent
P=HERE.parent
sys.path.insert(0,str(P/'strict883'))
from common import need,obj,source,verify_copy,sh,shex,write
ROOTS={'562':'042d1f5d74e785ae20323d7aff9e69cbff641935','883':'15075b208bc4e39fe034aced83775f62954987c5'}
AG='codex-rs/hepta-agentd/src/'
OP='codex-rs/hepta-bellman-operator/src/'
ND='codex-rs/hepta-ndu/src/'
def collect():
    need(HERE.name=='research-pass' and P.name=='step125-bz-clock','research directory')
    result={};data={}
    roots=[AG+'lib.rs',OP+'lib.rs',ND+'lib.rs',AG+'research_joint_portfolio.rs']
    paths=sorted(v['filename']for v in json.loads((HERE/'direction0.json').read_bytes())['files'] if v['filename'].endswith('.rs'))
    rel=sorted(set(paths)|set(roots))
    need(len(paths)==9 and all(name.startswith((AG,ND,OP))and '..'not in Path(name).parts for name in rel),'Rust selection')
    for v,root in ROOTS.items():
        area=P/('strict'+v)
        pins=json.loads((area/'inputs.json').read_bytes())
        need(pins['source_tree']==root,'input identity')
        where=area/'src'
        selected={}
        for name in rel:
            path=where/name
            if not path.exists():
                need(not path.is_symlink(),'regular absence')
                selected[name]=None
                continue
            need(path.is_file()and not path.is_symlink()and path.resolve().is_relative_to(where),'private source')
            b=path.read_bytes();h=obj('blob',b).hex()
            selected[name]=dict(bytes=len(b),sha256=shex(b),blob=h)
            if name in roots:
                need(b'/home/'not in b and b'/Users/'not in b,'portable module')
                data[h]=base64.b64encode(zlib.compress(b,9)).decode()
        result[v]=dict(root=root,selection=selected,pins=sh(area/'inputs.json'))
    record=dict(script=sh(Path(__file__)),time=time.strftime('%FT%TZ',time.gmtime()),paths=paths,roots=roots,
        inputs=result,archives=data,incoming=sh(HERE/'direction0.json'))
    raw=(json.dumps(record,sort_keys=True,separators=(',',':'))+'\n').encode()
    write(HERE/'module-evidence.json',raw)
    print('MODULE',shex(raw),base64.b64encode(zlib.compress(raw,9)).decode())
if __name__=='__main__':collect()
