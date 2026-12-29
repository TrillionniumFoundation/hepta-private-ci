"""Connect private materializations, changed module roots, and incoming source blob identities."""
from pathlib import Path
import sys,json,re,base64,zlib,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from trees import read,data,sha,obj,need,lookup,front,direction,verify_overlay,rewrite,PRIVATE,JOINT,LIB
AG='codex-rs/hepta-agentd/src/'
OP='codex-rs/hepta-bellman-operator/src/'
ND='codex-rs/hepta-ndu/src/'
def inspect():
    manifest=read('source.SHA256SUMS')
    need(sha(manifest)=='0a678669d05a5d7cb5adb10c85a670e90ead5a1701e93b759c16854e897cea67','source witness')
    pins={l.split('  ',1)[1]:l.split('  ',1)[0]for l in manifest.decode().splitlines()}
    for name in ['trees.py','trees.json','direction0.json','direction1.json','precursor.json','frontier.zb64']:
        need(pins[name]==sha(read(name)),'witness input')
    nodes=front();a,b=direction(0),direction(1);prior=data('precursor')
    need(verify_overlay(nodes,prior,a,b)==data('trees')['roots'],'base, main, private, joint')
    delta={k:prior.get(k)for k in a};delta[LIB]=b[LIB]
    base,private=rewrite(nodes,delta);need(base==PRIVATE[1],'private root')
    record=data('module-evidence')
    need(sha(read('module-evidence.json'))=='53c1a59b17ec6dd42f6770ebbd967d15622f8376b6db364745390d7f6c3ebbb9','materialized snapshot')
    need(record['script']==sha(read('map_source.py'))and record['incoming']==pins['direction0.json'],'capture source')
    expected=sorted(k for k in a if k.endswith('.rs'))
    need(len(expected)==9 and record['paths']==expected,'nine Rust deltas')
    roots=[AG+'lib.rs',OP+'lib.rs',ND+'lib.rs',AG+'research_joint_portfolio.rs']
    need(record['roots']==roots,'module sites')
    states={};sources=set();summary={}
    for v,tree,where in [('562',PRIVATE,private),('883',JOINT,nodes)]:
        desc=record['inputs'][v];k='inputs'+v
        need(sha(read(k+'.json'))==desc['pins'] and (data(k)['reference_commit'],data(k)['source_tree'])==tree and desc['root']==tree[1],'input pair')
        actual=desc['selection'];need(set(actual)==set(expected+roots),'all modules')
        text={};visible={}
        for name,item in actual.items():
            present=lookup(where,name)
            if not item:
                need(present is None,'absence')
                continue
            need(present==['100644',item['blob']],'physical source membership')
            if name in expected:visible[name]=item['blob']
            if name not in roots:continue
            h=item['blob'];sources.add(h)
            raw=zlib.decompress(base64.b64decode(record['archives'][h],validate=True))
            need(obj('blob',raw)==h and sha(raw)==item['sha256']and len(raw)==item['bytes'],'module bytes')
            text[name]=raw.decode().splitlines()
        targets=['research_joint_portfolio','modality_portfolio','modality_portfolio_protocol','joint_entropic','joint_world_model']
        sites={};exports={}
        for i,target in enumerate(targets):
            file=(AG if i==0 else ND if i in (1,2)else OP)+'lib.rs'
            body=text[file]
            declarations=[n+1 for n,s in enumerate(body)if s=='mod '+target+';']
            sites[target]=declarations
            exports[target]=[j+1 for j,s in enumerate(body)if s.startswith('pub use '+target+'::')]
            need(len(declarations)==(1 if v=='883'or i>=3 else 0),'ordinary root declaration')
            if declarations:need(not body[declarations[0]-2].lstrip().startswith('#['),'ungated declaration site')
        guard=False
        if v=='883':
            need(sites[targets[0]]==[53]and sites[targets[1]]==[26]and sites[targets[2]]==[27],'merged module roots')
            need(list(map(lambda name:len(exports[name]),targets[:3]))==[8,9,1],'public exports')
            tests=text[AG+'research_joint_portfolio.rs']
            guard=tests[349:352]==['#[cfg(test)]','#[path = "research_joint_portfolio_tests.rs"]','mod tests;']
            need(guard,'test-only module')
        else:
            need(not any(exports[k]for k in targets[:3]),'old exports')
        need(sites['joint_entropic']==[23] and sites['joint_world_model']==[24],'paired module declarations')
        summary[v]=dict(private_tree=tree[1],roots=sites,export_lines=exports,portfolio_test_module_guard=guard,physical_delta_paths=visible)
        states[v]=actual
    need(sources==set(record['archives']),'retained code scope')
    added=[k for k in expected if states['562'][k]is None]
    changed=[k for k in expected if k not in added and states['562'][k]['blob']!=states['883'][k]['blob']]
    need(added==[AG+'research_joint_portfolio.rs',AG+'research_joint_portfolio_tests.rs'] and len(changed)==7,'two additions and seven replacements')
    need(all(states[v][ND+k]is not None for v in ['562','883']for k in ['modality_portfolio.rs','modality_portfolio_protocol.rs','bin/ndu-modality-portfolio.rs']),'NDU files present on both versions')
    return dict(versions=summary,added=added,changed=changed,source_only=True,tests_executed_here=False,production_activation=False)
if __name__=='__main__':print(json.dumps(inspect(),indent=1,sort_keys=True))
