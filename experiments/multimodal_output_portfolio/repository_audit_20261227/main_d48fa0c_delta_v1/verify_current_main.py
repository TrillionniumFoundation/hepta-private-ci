"""Complete current-main inventory and bounded public-result arithmetic review."""
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction as F
import ast,gzip,hashlib,json

D=Path(__file__).resolve().parent
B=D.parent
PREFIX='research/wsp_continuation_20261226_29b5'

def read(p):return json.loads(Path(p).read_bytes())
def git(raw,kind='blob'):return hashlib.sha1(kind.encode()+b' '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'git_blob_sha':git(raw)}
def save(name,value):(D/name).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n')

old=json.loads(gzip.decompress((B/'root_latest_main_delta_455/FULL_TREE_INVENTORY.json.gz').read_bytes()))
top,research,sub,commit,compare=(read(D/n)for n in ('ROOT_TREE.json','RESEARCH_TREE.json','SUBTREE.json','COMMIT.json','COMPARE_IDENTITY.json'))
assert old['summary']['commit']==compare['base']=='fa24ba17912cf340026b16662e2a3682af198858'
assert commit['sha']==compare['head']=='d48fa0ccdf1179ba5b8764d9f3af64588e0cd7fa'
assert commit['tree']['sha']==top['sha']=='50102cb50ecd485b53e8b232bbdd3f3733d4e459'
assert len(commit['parents'])==1 and commit['parents'][0]['sha']==compare['base']
assert compare['status']=='ahead' and compare['commits']==1 and len(compare['files'])==92
assert not any(t['truncated']for t in (top,research,sub))
previous={r['path']:r for r in old['rows']}
rows={p:dict(r)for p,r in previous.items()if p!=PREFIX and not p.startswith(PREFIX+'/')}
newtop={r['path']:r for r in top['tree']};oldtop={p:r for p,r in previous.items()if '/'not in p}
assert set(newtop)==set(oldtop)
for name,r in newtop.items():
 if name!='research':assert all(r[k]==oldtop[name][k]for k in ('mode','type','sha'))
assert research['sha']==newtop['research']['sha']
oldresearch={p.split('/')[-1]:r for p,r in previous.items()if p.startswith('research/')and p.count('/')==1}
assert set(oldresearch)=={r['path']for r in research['tree']}
for r in research['tree']:
 if r['path']!=PREFIX.split('/')[-1]:assert all(r[k]==oldresearch[r['path']][k]for k in ('mode','type','sha'))
 else:assert r['sha']==sub['sha']
rows['research']['sha']=research['sha'];rows[PREFIX]={'path':PREFIX,'mode':'040000','type':'tree','sha':sub['sha']}
changed={r['filename']:r for r in compare['files']}
oldorigins=read(B/'root_latest_main_delta_455/SOURCE_ORIGINS.json')
origins={};allpins={};newpins={};py=[];jsons=[]
for r in sub['tree']:
 name=PREFIX+'/'+r['path'];item={k:r[k]for k in ('path','mode','type','sha')};item['path']=name
 if 'size'in r:item['size']=r['size']
 rows[name]=item
 if r['type']!='blob':continue
 path=D/'blobs'/r['sha'] if name in changed else Path(oldorigins[r['path']])
 raw=path.read_bytes();assert len(raw)==r['size'] and git(raw)==r['sha'],name
 origins[r['path']]=str(path.resolve());allpins[r['path']]=pin(raw)
 if name in changed:
  assert changed[name]['sha']==r['sha'];newpins[r['path']]=pin(raw)
  if name.endswith('.py'):ast.parse(raw,filename=name);py.append(name)
  if name.endswith('.json'):json.loads(raw);jsons.append(name)
added=[p for p in rows if p not in previous and rows[p]['type']=='blob']
modified=[p for p in rows if p in previous and rows[p]['type']=='blob'and rows[p]['sha']!=previous[p]['sha']]
deleted=[p for p in previous if p not in rows]
assert len(added)==89 and len(modified)==3 and not deleted and set(added+modified)==set(changed)
children=defaultdict(list)
for r in rows.values():
 p=str(Path(r['path']).parent);children[''if p=='.'else p].append(r)
directories={'':top['sha'],**{p:r['sha']for p,r in rows.items()if r['type']=='tree'}}
for d,want in directories.items():
 ordered=sorted(children[d],key=lambda r:(Path(r['path']).name+('/'if r['type']=='tree'else '')).encode())
 raw=b''.join(r['mode'].lstrip('0').encode()+b' '+Path(r['path']).name.encode()+b'\0'+bytes.fromhex(r['sha'])for r in ordered)
 assert git(raw,'tree')==want,d
summary={'schema':'hepta.complete-current-main-delta.v4','commit':commit['sha'],'previous_commit':compare['base'],
 'root_tree':top['sha'],'forward_commits':1,'types':dict(Counter(r['type']for r in rows.values())),
 'directory_objects_independently_recomputed':len(directories),'unique_flat_entries':len(rows),
 'blob_bytes_from_Git_API':sum(r.get('size',0)for r in rows.values()if r['type']=='blob'),
 'added_blobs':len(added),'modified_blobs':len(modified),'deleted_entries':0,
 'all_added_or_modified_blobs_read_and_verified':len(newpins),'all_current_prefix_blobs_read_and_verified':len(allpins),
 'added_or_modified_source_bytes':sum(p['bytes']for p in newpins.values()),'source_only_AST_parses':len(py),
 'JSON_syntax_reads':len(jsons),'all_other_top_level_and_research_subtrees_unchanged':True,
 'complete_path_inventory':True,'complete_every_line_semantic_audit':False,'new_model_executions':0}
save('INVENTORY_SUMMARY.json',summary);save('DIRECTORY_IDENTITIES.json',directories)
save('SOURCE_ORIGINS.json',origins);save('CHANGED_BLOB_IDENTITIES.json',newpins)
save('STATIC_SOURCE_COVERAGE.json',{'AST_only':py,'JSON_syntax_only':jsons,'candidate_imports':0})
full=(json.dumps({'summary':summary,'rows':sorted(rows.values(),key=lambda r:r['path'])},ensure_ascii=False,separators=(',',':'))+'\n').encode()
(D/'FULL_TREE_INVENTORY.json.gz').write_bytes(gzip.compress(full,compresslevel=9,mtime=0))

def source(name):return read(origins[name])
stats=source('nine_readout/PAIRED_STATISTICS.json');brief=source('nine_readout/NINE_RESULT_SUMMARY.public.json')
assert len(stats['summaries'])==brief['summaries']==216
passing=[]
for r in stats['summaries']:
 lbs={k:F(v)for k,v in r['lower_bounds'].items()}
 assert set(lbs)=={'mean','risk','calls','J'}
 passed=all(v>0 for v in lbs.values())
 assert passed==r['finite_sample_inequalities_pass']
 if passed:passing.append((r['law'],r['cohort'],r['candidate'],r['parent']))
assert len(passing)==brief['strict_quality_passes']==0 and brief['passing_groups']==[]
assert stats['current_population_qualification'] is False and stats['production_adoption'] is False
soft=source('soft_objective/RESULT.public.json');direct=soft['methods']['direct_ball'];adam=soft['methods']['projected_adam_1024']
rho=F(direct['PSD_lower_bound_used_exact']);lam=F(direct['nonnegative_multiplier_exact']);n=F(direct['norm_squared_exact'])
assert rho==F(1,1048576) and lam>=0 and 0<=n<=1
gap=lam*(1-n)+F(direct['stationarity_squared_exact'])/(rho+lam)
assert gap==F(direct['global_suboptimality_upper_exact']) and 0<=gap<F(552,10**18)
assert F(direct['objective_exact'])-gap==F(direct['global_unit_ball_dual_lower_exact'])
for method in (direct,adam):
 assert F(method['objective_exact'])==F(method['target_MSE_exact'])+F(method['protection_MSE_exact'])+rho*F(method['norm_squared_exact'])
 assert F(method['norm_squared_exact'])<=1
assert F(adam['objective_exact'])-F(direct['objective_exact'])==F(soft['Adam_minus_Direct_objective_exact'])
assert soft['reported_direct_protected_action_failures']==17
report={'passed':True,'source_commit':commit['sha'],'exact_quality_groups_checked':216,'lower_bounds_checked':864,
 'strict_population_conditions_passed':0,'Direct_soft_problem_gap_exact':str(gap),'Direct_soft_problem_gap_below_5_52e_minus16':True,
 'reported_protected_action_failures':17,'new_Actor_or_world_or_optimization_calls':0,
 'scope':'Checks published rational bounds and arithmetic; does not independently rerun private world sampling, moment accumulation, activation extraction or candidate training.',
 'full_recursive_NDU_not_established_by_WSP_proxy_J':True,'new_multimodal_NDU_gain_not_claimed':True}
save('PUBLIC_ARITHMETIC_REVIEW.json',report)
print(json.dumps({'inventory':summary,'arithmetic':report},ensure_ascii=False))
