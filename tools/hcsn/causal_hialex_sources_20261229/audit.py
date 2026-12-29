"""Offline eligibility upper bounds only. No GitHub requests or candidate body reads."""
import base64,csv,hashlib,json,lzma,re
from pathlib import Path

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
GIT=re.compile(r'[0-9a-f]{40}')
def need(flag,reason):
    if not flag:raise ValueError(reason)

def prev(module,file):
    return BASE/('causal_'+module+'_20261229')/file

def historical():
    names=set()
    old=set()
    files={}
    def read(p):
        b=p.read_bytes()
        files[str(p.relative_to(BASE))]=hashlib.sha256(b).hexdigest()
        return b
    def add(x):
        if isinstance(x,dict):
            for a,b in x.items():add(a);add(b)
        elif isinstance(x,list):
            for a in x:add(a)
        elif isinstance(x,str):
            if x.endswith('.hepta'):names.add(x)
            if GIT.fullmatch(x):old.add(x)
    for tag in ('language','context','online','transfer','codepool','operand','operand_final'):
        s=json.loads(read(prev(tag,'sources.json')))
        add(s)
        if tag in ('language','context'):
            for stem in s['blobs']:names.add('examples/hia_bootstrap/'+stem+'.hepta')
    for tag,file in [('crosshia','older.json'),('crosshia','trees.json'),('crosshia','selection.json'),
                    ('crosslex','INPUTS.json'),('regret_test','selection.json'),
                    ('hialex_transfer','SOURCES.json')]:
        add(json.loads(read(prev(tag,file))))
    for line in read(prev('body_audit','paths.tsv')).decode().splitlines():
        oid,_,path=line.split('\t')
        old.add(oid)
        if path.endswith('.hepta'):names.add(path)
    for row in csv.DictReader(read(prev('branches','variants.tsv')).decode().splitlines(),delimiter='\t'):
        old.add(row['blob'])
        if row['relative_path'].endswith('.hepta'):names.add('tools/hcsn/'+row['relative_path'])
    for module,field,table in [('qualification','parts','topics.tsv'),('research','files','trees.tsv')]:
        info=json.loads(read(prev(module,'evidence.json')))
        trees=list(csv.DictReader(read(prev(module,table)).decode().splitlines(),delimiter='\t'))
        encoded=b''.join(read(prev(module,x)).strip() for x in info[field])
        rows=lzma.decompress(base64.b64decode(encoded,validate=True))
        need(hashlib.sha256(rows).hexdigest()==info['encoded_index_sha256'],'old path inventory')
        for line in rows.decode().splitlines():
            indices,path=line.split('\t')
            if path.endswith('.hepta'):
                tree=trees[int(indices.split(',')[0])]
                names.add(module+'/'+tree['directory']+'/'+path)
    read(prev('hialex_online','FUTURE_ZH.md'))
    return old,names,files

def check():
    s=json.loads((HERE/'METADATA.json').read_bytes())
    old,paths,files=historical()
    all_repos=set(s['public_repositories'])
    excluded=set(s['excluded'])
    need(s['owner']=='TrillionniumFoundation' and len(all_repos)==14 and
         excluded=={'Hepta','hepta-runtime','hepta-private-ci','HeptaBao','HeptaKernel',
                    'Trillionnium-Chain'},'organization')
    roots=set()
    dates=('2026-11-30','2026-10-31','2026-09-30')
    summaries={}
    for repo in s['complete']:
        name=repo['repo']
        need(not repo['truncated'] and repo['branch']=='main' and not repo['files'] and
             repo['hia_branch_matches']==0,'negative project')
        seen={repo['tree']}
        need([x['month'] for x in repo['history']]==list(dates),'month coverage')
        for e in repo['history']:
            if e.get('none'):continue
            need(GIT.fullmatch(e['commit']) and GIT.fullmatch(e['tree']),'history identity')
            if e.get('same'):need(e['tree'] in seen,'tree reuse')
            else:
                need(e['tree'] not in seen and e['records']>0 and not e['files'],'prior tree')
                seen.add(e['tree'])
        summaries[name]=dict(trees=len(seen),matched_hepta_files=0,snapshot_complete=True)
        roots.update(seen)
    unrelated=s['related_public_roots']
    need(len(unrelated)==7 and all(x['records']==4 and x['hepta']==0 and
         GIT.fullmatch(x['tree']) and GIT.fullmatch(x['commit']) for x in unrelated),'external')
    need(len({x['tree'] for x in unrelated})==1,'shared tree')
    partial=s['partial']
    project=partial['repo']
    need(project=='TrillionniumFoundation/HeptaTorch' and not partial['root_hepta_files'],'partial root')
    sub=partial['subtrees']
    need(len({x['path'] for x in sub})==len(sub)==20,'partial coverage')
    need(all(GIT.fullmatch(x['sha']) and x['records']>=len(x['files']) for x in sub),'subtree identity')
    rows=[r for x in sub for r in x['files']]
    need(len(rows)==len(set(x[0] for x in rows)) and
         all(path.endswith('.hepta') and GIT.fullmatch(oid) for path,oid,n,m in rows),'paths')
    ok=[(path,oid) for path,oid,n,mode in rows if mode in ('100644','100755') and 12320<=n<=524288]
    clean=[(p,h) for p,h in ok if p not in paths and h not in old]
    distinct=len({h for _,h in clean})
    summaries[project]=dict(matched_hepta_files=len(rows),regular_in_range=len(ok),
                            old_collisions=len(ok)-len(clean),distinct_surviving_observed=distinct,
                            duplicates=len(clean)-distinct,snapshot_complete=False,
                            complete_subtrees=sum(bool(x['recursive']) for x in sub))
    need({s['owner']+'/'+n for n in all_repos-excluded}==set(summaries),'missing repo')
    need(len(summaries)==8,'projects')
    return dict(previous_sha_identifiers=len(old),previous_hepta_paths=len(paths),checked=files,
                complete_zero_hepta_trees=len(roots),external_additional_zero_hepta_trees=1,projects=summaries,source_pass=False,
                complete_ready_projects=0,possible_projects_in_checked_snapshots=int(distinct>=12),
                candidate_bodies_fetched=0,scored_targets=0)

if __name__=='__main__':
    print(json.dumps(check(),indent=2,sort_keys=True))
