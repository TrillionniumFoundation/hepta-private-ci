"""ROOT pure byte/JSON/text inspector; no candidate execution or parsing."""
import hashlib,json,re,difflib
from pathlib import Path
ROOT=Path('/tmp/hepta-ndu-root-20261218-recovered')
P=json.loads((ROOT/'legacy_v2_root_packet.json').read_text());D=json.loads(P['delivery']);F=P['files'];C=[]
def ck(n,b):C.append({'name':n,'pass':bool(b)})
def ident(t):
 b=t.encode();return len(b),hashlib.sha256(b).hexdigest(),hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def pin(x):
 got=ident(F[x['path']]);ck(x['path']+':bytes/SHA/git',got==(x['bytes'],x['sha256'],x['blob']));ck(x['path']+':lines',len(F[x['path']].splitlines())==x['lines'])
for x in D['source_files']+D['documents']:pin(x)
ck('peer original hash',ident(F['PEER_ZH.md'])==(6026,'1ec9b52e4a8145319b8be5af69f3249506b84265bdaae331cfff89366e6c6b92','c9b02ffa4bc894fb6f2c6c744ee33f40780c10d7'))
ck('peer replay identity',ident(F['PEER_REPLAY.json'])[2]=='b0844e5c5b8e1056133558116f2e9cf067f6d457')
old={};added=deleted=0
for x in D['source_files']:
 path=x['path'];r=P['preimages'][path]
 if x['base_blob'] is None:
  ck(path+':actual new path 404',r.get('isError') is True and 'GitHub API error 404:' in r['content'][0]['text']);old[path]=''
 else:
  v=r['structuredContent'];old[path]=v['content']
  ck(path+':fresh preimage',not r.get('isError') and v['encoding']=='utf-8' and v['sha']==x['base_blob']==ident(v['content'])[2])
 for line in difflib.unified_diff(old[path].splitlines(),F[path].splitlines(),n=0):
  if line.startswith('+') and not line.startswith('+++'):added+=1
  if line.startswith('-') and not line.startswith('---'):deleted+=1
 if path.endswith('_tests.rs') and old[path]:
  names=lambda t:set(re.findall(r'^(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+([A-Za-z0-9_]+)',t,re.M))
  ck(path+':old top-level functions retained',names(old[path])<=names(F[path]))
delta=json.loads(F['EXACT_DELTA.json']);blocks=0
for item in delta['files']:
 path=item['path'];text=old[path]
 ck(path+':delta preimage identity',ident(text)[2]==item['base_blob'])
 for i,r in enumerate(item['replacements']):
  ck(path+':unique forward '+str(i),text.count(r['before'])==1);text=text.replace(r['before'],r['after'],1);blocks+=1
 ck(path+':exact forward',text==F[path] and ident(text)[2]==item['new_blob'])
 for i,r in reversed(list(enumerate(item['replacements']))):
  ck(path+':unique inverse '+str(i),text.count(r['after'])==1);text=text.replace(r['after'],r['before'],1)
 ck(path+':exact inverse',text==old[path])
ck('exact32 replacements',blocks==32==delta['substitution_blocks'])
ck('actual source diff counts',(added,deleted)==(388,21)==(delta['added'],delta['deleted']))
ck('within800 nonmechanical source plus contract',added+deleted+D['contract_lines']<=800)
ck('two new files separately full-read',len([x for x in D['source_files'] if x['base_blob'] is None])==2)
ck('explicit capacity dependency',D['capacity_v2_package']=='e8bc35075773406c0652e3a6d971b0e1fa5efd8b')
ck('15 source bytes',sum(len(F[x['path']].encode()) for x in D['source_files'])==166134)
report={'schema':'hepta.root.legacy-attempt-source-reception.v2','preimage_ref':P['preimage_ref'],'source_package':'45ecbcad5e7d0e69eed5d44d04cca1262b9ba6e4','capacity_source_commit':'73078e959cacb4b0fe6c97b9e9cd854ce64a59fa','checks':C,'check_count':len(C),'failures':[x for x in C if not x['pass']],'full_semantic_read_files':{'shared_terminal_legacy_settlement.rs':173,'shared_terminal_legacy_attempt_tests.rs':60,'shared_terminal_attempt_settlement.rs':161,'shared_terminal_attempt_native_tests.rs':130,'shared_terminal_attempt_bootstrap.rs':64,'CONTRACT_ZH.md':46,'PEER_ZH.md':58},'other_semantic_scope':'All32 exact changes, complete protocol envelopes and handle, common owner run/dispatch, process-memory rejection context; existing other bodies not newly claimed fully read','actual_compiled':False,'actual_tests':False,'candidate_execution':False,'candidate_AST':False,'added':added,'deleted':deleted,'remaining':'new-source whole-crate gate, lifetime rollover, full outside callers and complete cost accounting'}
(ROOT/'legacy_v2_ROOT_RECEPTION.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'checks':len(C),'failures':report['failures'],'source_added':added,'source_deleted':deleted}))
raise SystemExit(bool(report['failures']))
