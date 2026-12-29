"""Exact selected imports and public re-exports. Textual checks carry no runtime claim."""
from pathlib import Path
import re,sys,zlib,json,base64
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,sha,obj,need
from check_module import AG,ND,OP
from check_owners import census,envelope
from check_consumer import source
TY='codex-rs/hepta-types/src/'
def public(raw):
    out={}
    for i,line in enumerate(raw.splitlines(),1):
        m=re.fullmatch(r'pub use ([A-Za-z0-9_]+)::([A-Za-z0-9_]+)(?: as ([A-Za-z0-9_]+))?;',line)
        if not m:continue
        module,item,alias=m.groups()
        out.setdefault(alias or item,[]).append([module,item,i])
    return out
def inspect():
    files,_=census()
    source('562');source('883')
    preserved=envelope('shared-modules','LINKED')
    need(set(preserved)=={TY+'lib.rs',AG+'retained_selection.rs'},'additional source scope')
    roots=data('module-evidence')
    raw={}
    for v in ('562','883'):
        selected={}
        for k,(h,checksum,encoded)in preserved.items():
            body=zlib.decompress(base64.b64decode(encoded,validate=True))
            need(obj('blob',body)==h and sha(body)==checksum,'additional module')
            lib,path=k.split('/',2)[1:]
            need(files[v][lib][path]==['100644',h],'bound member')
            selected[k]=body.decode()
        for name in roots['roots']:
            record=roots['inputs'][v]['selection'][name]
            if record is None:continue
            h=record['blob'];body=zlib.decompress(base64.b64decode(roots['archives'][h],validate=True))
            need(obj('blob',body)==h and sha(body)==record['sha256'],'retained module')
            lib,path=name.split('/',2)[1:]
            need(files[v][lib][path]==['100644',h],'same tracked member')
            selected[name]=body.decode()
        raw[v]=selected
    target=raw['883'][AG+'research_joint_portfolio.rs'].splitlines()
    imports={}
    for i,s in enumerate(target,1):
        m=re.fullmatch(r'use (codex_hepta_(?:bellman_operator|ndu|types))::([A-Za-z0-9_]+);',s)
        if m:imports.setdefault(m[1],{})[m[2]]=i
    owners={'codex_hepta_bellman_operator':OP,'codex_hepta_ndu':ND,'codex_hepta_types':TY}
    need(set(imports)==set(owners)and [len(imports[k])for k in owners]==[7,7,3],'incoming imports')
    need(sorted(i for p in imports.values()for i in p.values())==list(range(12,29)),'import locations')
    versions={};public_retained=set()
    for v in ('562','883'):
        matches={};no_site={}
        for lib,key in owners.items():
            defs=public(raw[v][key+'lib.rs']);matches[lib]={};no_site[lib]=[]
            for symbol,line in imports[lib].items():
                locations=defs.get(symbol,[])
                if not locations:no_site[lib].append(symbol);continue
                need(len(locations)==1,'one exact re-export')
                matches[lib][symbol]=dict(incoming_line=line,site=locations[0])
            need(len(no_site[lib])==(7 if v=='562'and key==ND else 0),'observed aliases')
        entry=raw[v][AG+'lib.rs'];retained=raw[v][AG+'retained_selection.rs']
        exports=public(entry)
        prior={k:x[0]for k,x in exports.items()if len(x)==1 and x[0][0]=='retained_selection'}
        need(len(prior)==5 and all(k in read('shared.rs').decode()for k in prior),'retained consumer exports')
        if not public_retained:public_retained=set(prior)
        need(set(prior)==public_retained,'five retained exports')
        study={k:x[0]for k,x in exports.items()if len(x)==1 and x[0][0]=='research_joint_portfolio'}
        need(len(study)==(0 if v=='562'else 8)and all(k in read('portfolio.rs').decode()for k in study),'study consumer exports')
        claims=[s for s in retained.splitlines()if s.startswith('pub fn ')]
        need(claims==['pub fn recheck_retained_selection_v1(','pub fn read_retained_selection_v1('],'retained signatures')
        versions[v]=dict(reference_incoming=v=='883',research_reexports=study,retained_reexports=prior,
            direct_matches=matches,no_exact_public_reexport=no_site,matching_sites=sum(len(z)for z in matches.values()))
    return dict(imports=17,selected_exports=versions,source_only=True,production_activation=False)
if __name__=='__main__':print(json.dumps(inspect(),indent=1,sort_keys=True))
