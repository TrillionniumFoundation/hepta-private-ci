"""Check both the file registry and captured native test envelopes. Git is optional, read-only."""
from pathlib import Path
import argparse,subprocess as sp,os,json,hashlib,re,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from check135 import need,sha,compare,originals
def read(s):return json.loads((D/s).read_bytes())
def git(repo,*args):
    return sp.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_OPTIONAL_LOCKS':'0','GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0','GIT_ALLOW_PROTOCOL':'file'})
def verify(repo=None):
    projection=read('projection.json')
    final=read('candidate.json')
    publish=read('publication.json')
    check=read('review.json')
    actual=compare(*originals())
    need(check['state']=='succeeded'and check['exit']==0 and '"mode": "--push"'in check['output'],'pre-push')
    anchor,tip=projection['base'],projection['start']
    steps=projection['steps']
    need(tip[0]=='8115db44df8d1cec656fb28747a6bb71441ca83b' and len(steps)==8,'pinned start')
    need([steps[-1]['commit'],steps[-1]['tree']]==[final['parent'],final['ancestor']]==[publish['parent'],publish['ancestor']],'publication parent')
    need(publish['after']==publish['dest']=='f233aef5d0749e14900734eddf900bb8d12d80f9','published')
    need('verified '+publish['dest']+' '+publish['tree'] in check['output'],'push tree')
    need(actual['prior']==final['ancestor']and actual['stage_only']==publish['tree']==final['tree'],'test on published tree')
    need(sha((D/'candidate.patch').read_bytes())==final['patch_sha256'],'patch')
    need(len(publish['files'])==len(final['files'])==7 and {p:h for p,h in publish['files']}=={p:h for p,b,h in final['files']},'published edits')
    need(all(p+' '+h in check['output']for p,h in publish['files']),'reviewed objects')
    missing=set(projection['initial_drift'])
    inherited=set(projection['inherited_evidence'])
    need(len(inherited)==208 and all(p.startswith('evidence/')for p in inherited)and len(missing)==33,'previous state')
    need(projection['pins']==2613 and projection['required']==2517,'scope')
    uses=projection['uses']
    need(len(uses)==19 and set().union(*map(set,uses.values()))==set(projection['use_sources'])and len(projection['use_sources'])==31,'use list')
    need(len(projection['qualification'])==23 and not projection['production_activation'],'gate scope')
    if repo:
        corpus=json.loads(git(repo,'cat-file','blob',anchor[0]+':config/pon/pq-cross-branch-corpus-v1.json'))
        registry=json.loads(git(repo,'cat-file','blob',anchor[0]+':config/pon/hash-use-contract-v1.json'))
        need({k:v['source_paths']for k,v in registry['uses'].items()}==uses,'use paths')
        need(len(corpus['pinned_blobs'])==2613 and len(set(corpus['required_paths']))==2517,'repository corpus')
        for p,(h,digest)in projection['use_sources'].items():
            need(sha(git(repo,'cat-file','blob',anchor[0]+':'+p))==digest==registry['source_files'][p]['sha256'],'registered bytes')
        for p,(h,digest)in projection['qualification'].items():
            need(sha(git(repo,'cat-file','blob',projection['gate_source']+':'+p))==digest,'qualification bytes')
    for step in steps+[dict(final,commit=publish['dest'])]:
        if 'changes'in step:
            for f,before,after,fixed in step['changes']:
                if fixed is not None:
                    need((f in missing)==(fixed!=before),'earlier pin')
                    if after==fixed:missing.discard(f)
                    else:missing.add(f)
        else:missing=set(step['extra'])
        need(missing==set(step['extra']) and not missing&inherited,'drift')
        need(len(missing)+len(inherited)==step['required_different']==2613-step['pin_matches'],'totals')
        need(not step['native_drift']and len(step['use_drift'])==1,'recorded scopes')
        if repo:
            oid=step['commit']
            need(git(repo,'show','--no-patch','--format=%P %T',oid).decode().strip().split()==[tip[0],step['tree']],'commit edge')
            entries={row.split(b'\t',1)[1].decode():row.split(b'\t',1)[0].split()[2].decode()for row in git(repo,'ls-tree','-rz',oid).split(b'\0')if row}
            need(set(corpus['required_paths'])<=entries.keys() and all(entries[p]==h for p,h in projection['watch'].items()),'registry objects')
            diff={p for p,h in corpus['pinned_blobs'].items() if entries[p]!=h}
            need(diff==inherited|missing and diff<=set(corpus['required_paths']),'actual pin disagreements')
            for section,label in [('qualification','native_drift'),('use_sources','use_drift')]:
                need(sorted(p for p,(h,digest)in projection[section].items() if entries[p]!=h)==step[label],section)
            changes=step.get('changes')or step['files']
            need(set(git(repo,'diff-tree','-r','--no-commit-id','--name-only',tip[0],oid).decode().splitlines())=={row[0]for row in changes},'full changed paths')
            for f,old,new,*_ in changes:
                need(entries[f]==new,'post-edit object')
                if old:need(git(repo,'rev-parse',tip[0]+':'+f).decode().strip()==old,'pre-edit object')
        tip=[step['commit'],step['tree']]
    affected=sorted(k for k,v in uses.items()if set(v)&set(final['use_drift']))
    need(affected==['storage-bep52-root','storage-cell-chunks'],'registered scope')
    return dict(branch=publish['branch'],commit=tip[0],tree=tip[1],affected=affected,
        native=actual,uses=19,registered_files=31,registered_identical=30,
        matched=final['pin_matches'],different=final['required_different'],inherited=len(inherited),
        development_only=True,production_activation=False)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--repo',type=Path)
    print(json.dumps(verify(ap.parse_args().repo),sort_keys=True,indent=2))
