"""After the complete Actor seal, qualify reuse or recompute both baselines."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,math,signal,struct,sys,time,traceback
import exact_graph
import value_core as core
from event_io import need,pin,read,json_read,jb,scalar,compare
from qualification_common import contract,budget,first_legal,stage_resources,manifest_identity
from io_contract import install_scope
from bounded_io import Writer
ARMS=('e6','r3');LAWS=('learned','independent')

def safe_relative(name):
 path=Path(name);need(not path.is_absolute() and '..' not in path.parts and str(path)==name,'relative artifact path');return path

def parse_values(raw,n):
 obj=json.loads(gzip.decompress(raw));need(set(obj)=={'values_exact'} and len(obj['values_exact'])==n,'complete value axes')
 return [core.bounded(F(x)) for x in obj['values_exact']]

def forward_comparison(new,old,new_actions,old_actions,masks,counts):
 n=len(masks);need(len(new)==len(old)==n*400 and len(new_actions)==len(old_actions)==n,'complete forward/action axes')
 by_column=[0]*50;rows=[];first=None;maximum=0.;numeric=0
 for i,(a,b,mask) in enumerate(zip(struct.iter_unpack('<50d',new),struct.iter_unpack('<50d',old),masks)):
  need(all(math.isfinite(x) for x in a+b),'finite saved forward words')
  need(first_legal(a[:6],mask)==new_actions[i] and first_legal(b[:6],mask)==old_actions[i],'both recorded policies match their own Q/mask')
  counts['first_legal_decodes']+=2;row_diff=False
  for j in range(50):
   offset=(i*50+j)*8;different=new[offset:offset+8]!=old[offset:offset+8]
   if different:
    by_column[j]+=1;row_diff=True
    if first is None:first=dict(row=i,column=j,new_word_le=new[offset:offset+8].hex(),old_word_le=old[offset:offset+8].hex())
   numeric+=a[j]!=b[j];maximum=max(maximum,abs(a[j]-b[j]))
  if row_diff:rows.append(i)
 changed=[i for i,(a,b) in enumerate(zip(new_actions,old_actions)) if a!=b]
 counts['forward_words_compared']+=n*50
 return dict(words=n*50,word_differences=sum(by_column),numeric_differences=numeric,per_column_word_differences=by_column,
  word_difference_rows=rows,first=first,maximum_absolute_difference=maximum,action_difference_indices=changed,
  action_differences=len(changed),root_action_changed=bool(changed and changed[0]==0))

def pmf_payload(p):
 return dict(payoff=[dict(payoff=str(r),mass=str(m)) for r,m in sorted(p['payoff'].items())],
  occupancy_exact=list(map(str,p['occupancy'])),firsthit_exact={str(i):str(x) for i,x in p['firsthit'].items()},
  mean=scalar(p['mean']),cvar95=scalar(p['cvar95']),bucket_entries=p['bucket_entries'],path_edges=p['path_edges'])

def validate_old_pmf(raw,canonical,summary,n,counts):
 data=json.loads(gzip.decompress(raw));payoff={F(x['payoff']):core.bounded(F(x['mass'])) for x in data['payoff']}
 need(len(payoff)==len(data['payoff']) and all(x>=0 for x in payoff.values()) and sum(payoff.values(),F(0))==1,'complete original binary PMF')
 mean=core.bounded(sum((r*m for r,m in payoff.items()),F(0)))
 need(mean==canonical[0]==F(data['mean']['exact']),'old PMF/canonical root identity')
 occupancy=list(map(F,data['occupancy_exact']));need(len(occupancy)==n and all(x>=0 for x in occupancy),'old occupancy axes')
 need(sum(occupancy,F(0))==F(summary['calls']['exact']),'old occupancy/calls identity')
 risk=core.cvar_loss(payoff,F(95,100));need(risk==F(data['cvar95']['exact'])==F(summary['cvar95']['exact']),'old CVaR identity')
 counts['old_PMF_validation']+=1;return data

def new_summary(legacy,canonical,details,pmfs):
 result={}
 for a in ARMS:
  v=canonical[a];hit,calls,cont=details[a];pmf=pmfs[a];gain=legacy[a][0]-legacy['e6'][0]
  result[a]=dict(legacy=dict(root_value=scalar(legacy[a][0]),comparisons={b:compare(legacy[a],legacy[b]) for b in ARMS}),
   posterior_canonical=dict(root_value=scalar(v[0]),comparisons={b:compare(v,canonical[b]) for b in ARMS}),
   canonical_minus_legacy_root=scalar(v[0]-legacy[a][0]),canonical_minus_legacy_max_absolute=scalar(max(abs(x-y) for x,y in zip(v,legacy[a]))),
   calls=scalar(calls[0]),continuation=scalar(cont[0]),first_hit=scalar(hit[0]),task_fees=scalar(pmf['fees']),
   terminal_certificate_calls=scalar(pmf['terminal_certificate_calls']),break_even_per_inclusive_call=scalar(gain/calls[0]),
   break_even_per_terminal_certificate=scalar(gain/pmf['terminal_certificate_calls']) if pmf['terminal_certificate_calls'] else None,
   cvar95=scalar(pmf['cvar95']),cvar95_difference={b:scalar(pmf['cvar95']-pmfs[b]['cvar95']) for b in ARMS})
 return result

def main(root,protocol_sha):
 entered=time.monotonic();root,p,m=contract(root,protocol_sha);_,check=budget('comparison',p)
 out=Writer(root/'comparison',cap=100663296);rows=[];qualified_cases=[];events=[];opened=set();seen=set()
 counts=dict(worlds_completed=0,worlds_reused=0,worlds_recomputed=0,legacy_DP=0,canonical_DP=0,complete_PMF=0,
  values_reused=0,PMF_reused=0,old_PMF_validation=0,first_legal_decodes=0,forward_words_compared=0,Actor=0,teacher_maxDP=0,fit=0,new_worlds=0)
 result=dict(schema='hepta.originalast64.comparison-result.v1',completed=False,counts=counts,
  source_protocol_sha256=protocol_sha,production_NDU_qualified=False)
 try:
  actor=root/'actor';seal=json_read(actor/'SEALED_ORIGINAL_ACTORS.json')
  need(seal['schema']=='hepta.originalast64.actor-seal.v1' and seal['source_protocol_sha256']==protocol_sha,'original Actor seal')
  need(seal['counts']['Actor_calls_started']==seal['counts']['Actor_calls_completed']==57622 and seal['counts']['worlds_completed']==64,'all Actor calls sealed')
  need(seal['old_reference_payloads_read']==0 and seal['complete_before_old_reference_payload_reads'],'no old payload read before seal')
  need(seal['profile_sha256']==p['original_numeric_profile_sha256'],'sealed original profile')
  actor_manifest=json_read(actor/'OUTPUT_MANIFEST.json',seal['manifest']);apins={}
  for entry in actor_manifest:
   name=entry['name'];safe_relative(name);need(name not in apins,'unique Actor output')
   apins[name]={k:entry[k] for k in ('bytes','sha256')};read(actor/name,apins[name])
  need(set(apins)|{'OUTPUT_MANIFEST.json','SEALED_ORIGINAL_ACTORS.json'}=={str(x.relative_to(actor)) for x in actor.rglob('*') if x.is_file()},'complete Actor file closure')
  actor_result=json_read(actor/'RESULT.json',apins['RESULT.json']);need(actor_result['completed'],'successful Actor result')
  ai=json_read(actor/'ALL_ACTOR_OUTPUTS.json',apins['ALL_ACTOR_OUTPUTS.json'])
  need(ai['worlds']==64 and ai['states']==28811 and ai['model_sha256']==m['model_sha256'],'Actor/input model/count identity')
  acases={x['output_name']:x for x in ai['cases']};need(len(acases)==64,'64 unique sealed cases')
  declaration=json_read(root/'DECLARED_COMPARISON_INPUTS.json',p['declared_comparison']);refs=dict(declaration['files'])
  bindings=json_read(root/'EVALUATION_POLICY_BINDINGS.json',p['evaluation_policy_bindings'])
  need(bindings['policy_hash_equalities']==128 and bindings['old_evaluator_legacy_action_reuse_empty'],'old evaluated parent policy bindings')
  need(set(bindings['cases'])==set(acases),'all64 policy bindings')
  for path,identity in bindings['files'].items():
   need(path not in refs or refs[path]==identity,'consistent reference identity');refs[path]=identity
  permitted=[root/name for name in p['sources']]+[root/'PROTOCOL.json',root/'INPUT_MANIFEST.json',root/'DECLARED_COMPARISON_INPUTS.json',root/'EVALUATION_POLICY_BINDINGS.json']
  permitted += [root/name for name in m['files'] if name.startswith('allowed/')]
  permitted += [actor/name for name in apins]+[actor/'OUTPUT_MANIFEST.json',actor/'SEALED_ORIGINAL_ACTORS.json']+list(refs)
  events,opened=install_scope(permitted,out.root,m['dependency_roots'])
  def old_read(path):
   need(path in refs,'declared old reference');raw=read(Path(path),refs[path]);seen.add(path);return raw
  def old_json(path):
   raw=old_read(path);return json.loads(gzip.decompress(raw) if path.endswith('.gz') else raw)
  old_actor=old_json(declaration['old_actor_result']);old_evaluation=old_json(declaration['old_evaluation_result'])
  need(old_actor['completed'] and old_actor['Actor_calls']==57622 and old_actor['worlds_completed']==64,'pinned old Actor completion')
  need(old_evaluation['completed'] and old_evaluation['worlds']==64 and old_evaluation['states']==28811,'pinned old evaluation completion')
  result['complete_new_Actor_seal_verified_before_first_old_payload']=True
  for case in m['cases']:
   check();name=case['output_name'];n=case['states'];prefix=name+'/';saved=acases[name]
   common=('case_id','output_name','ordinal','group','split','states');need(all(case[k]==saved[k] for k in common),'case identity')
   allowed=json_read(root/case['world'],m['files'][case['world']]);world=old_json(case['raw_world'])
   need(set(allowed)=={'public','states','masks','root'} and world['root']==0,'allowed world root/schema')
   need(jb({k:world[k] for k in ('public','states','masks','root')})==jb(allowed),'full state/mask/public/root identity with fixed raw law')
   need(set(world['raw_laws'])==set(LAWS),'both fixed laws')
   old_summary=old_json(case['old_summary']);need(all(old_summary[k]==case[k] for k in common),'old summary case identity')
   actions={};old_actions={};fd={};new_files={}
   for a in ARMS:
    action_name=prefix+a+'_ACTIONS.u8';forward_name=prefix+a+'_FORWARD50.f64le.gz'
    need(saved['actions'][a]['name']==action_name and saved['forward'][a]['name']==forward_name,'fixed Actor output paths')
    actions[a]=read(actor/action_name,apins[action_name]);old_actions[a]=old_read(case['old_actions'][a])
    need(old_read(bindings['cases'][name][a])==old_actions[a],'actual old evaluated action bytes equal old Actor action bytes')
    forward=gzip.decompress(read(actor/forward_name,apins[forward_name]));old_forward=gzip.decompress(old_read(case['old_forward'][a]))
    fd[a]=forward_comparison(forward,old_forward,actions[a],old_actions[a],world['masks'],counts)
    new_files[a]=dict(actions=dict(path=str(actor/action_name),**apins[action_name]),forward=dict(path=str(actor/forward_name),**apins[forward_name]),legacy={},canonical={},pmf={})
   changed_world=any(actions[a]!=old_actions[a] for a in ARMS)
   changed={a:{i for i,(x,y) in enumerate(zip(actions[a],actions['e6'])) if x!=y} for a in ARMS}
   row={k:case[k] for k in common};row.update(forward_comparison=fd,world_recomputed=changed_world,laws={},differences_from_old={})
   for lname in LAWS:
    previous={};raw_payloads={}
    for a in ARMS:
     paths=case['old_evaluation'][a][lname];raw_payloads[a]={field:old_read(paths[field]) for field in ('legacy','canonical','pmf')}
     previous[a]={field:parse_values(raw_payloads[a][field],n) for field in ('legacy','canonical')}
     validate_old_pmf(raw_payloads[a]['pmf'],previous[a]['canonical'],old_summary['laws'][lname][a],n,counts)
    legacy={};canonical={};details={};pmfs={};new_payloads={}
    if changed_world:
     rawlaw=world['raw_laws'][lname];law=core.parse_law(rawlaw,world['states'],world['masks'])
     posterior=[F(float(x)) for x in rawlaw['posterior']];proper=exact_graph.posterior_canonical(law,posterior)
     for a in ARMS:
      legacy[a]=core.evaluate_policy(law,actions[a],changed[a])[0];counts['legacy_DP']+=1
      v,hit,calls,cont=core.evaluate_policy(proper,actions[a],changed[a]);counts['canonical_DP']+=1
      canonical[a]=v;details[a]=(hit,calls,cont)
      pmf=exact_graph.complete_pmf(law,posterior,actions[a],changed[a]);pmfs[a]=pmf;counts['complete_PMF']+=1
      need(pmf['mean']==v[0] and pmf['calls']==calls[0] and pmf['continuation']==cont[0],'new PMF/value/call identity')
      need(sum(pmf['firsthit'].values(),F(0))==hit[0],'new relative-E6 firsthit identity')
      new_payloads[a]={'legacy':gzip.compress(jb(dict(values_exact=list(map(str,legacy[a])))),mtime=0),
       'canonical':gzip.compress(jb(dict(values_exact=list(map(str,v)))),mtime=0),
       'pmf':gzip.compress(jb(pmf_payload(pmf)),mtime=0)}
     row['laws'][lname]=new_summary(legacy,canonical,details,pmfs)
    else:
     for a in ARMS:
      legacy[a]=previous[a]['legacy'];canonical[a]=previous[a]['canonical'];new_payloads[a]=raw_payloads[a]
      counts['values_reused']+=2;counts['PMF_reused']+=1
     row['laws'][lname]={a:old_summary['laws'][lname][a] for a in ARMS}
    row['differences_from_old'][lname]={}
    for a in ARMS:
     row['differences_from_old'][lname][a]=dict(legacy=compare(legacy[a],previous[a]['legacy']),canonical=compare(canonical[a],previous[a]['canonical']))
     for field,suffix in (('legacy','LEGACY_VALUES'),('canonical','CANONICAL_VALUES'),('pmf','COMPLETE_PMF')):
      record=out.save(prefix+a+'_'+lname+'_'+suffix+'.json.gz',new_payloads[a][field])
      new_files[a][field][lname]=dict(path=str(out.root/record['name']),bytes=record['bytes'],sha256=record['sha256'])
   counts['worlds_recomputed' if changed_world else 'worlds_reused']+=1;counts['worlds_completed']+=1
   row['reuse_rule']='both parents and relative-E6 firsthit reference identical' if not changed_world else 'both parents fully reevaluated under both fixed laws'
   sr=out.json(prefix+'SUMMARY.json',row);out.json(prefix+'ACTION_AND_FORWARD_COMPARISON.json',fd);rows.append(row)
   xr=saved['E6_X85'];need(xr['name']==prefix+'E6_X85.f64le.gz','fixed E6 X85 path')
   qualified_cases.append(dict({k:case[k] for k in common},world=dict(path=str(root/case['world']),**m['files'][case['world']]),
    raw_world=dict(path=case['raw_world'],**refs[case['raw_world']]),baselines=new_files,
    E6_X85=dict(path=str(actor/xr['name']),**apins[xr['name']]),
    summary=dict(path=str(out.root/sr['name']),bytes=sr['bytes'],sha256=sr['sha256']),old_checked_baselines_retained=True))
   if len(rows)%16==0:print(json.dumps(dict(phase='qualify-baselines',worlds=len(rows),recomputed=counts['worlds_recomputed'])),flush=True)
  need(counts['worlds_completed']==64 and counts['worlds_reused']+counts['worlds_recomputed']==64,'64 fixed worlds qualified')
  need(counts['forward_words_compared']==28811*50*2 and counts['first_legal_decodes']==28811*4,'complete forward/action comparison')
  need(counts['old_PMF_validation']==256,'all original economic PMF identities')
  need(counts['legacy_DP']==counts['canonical_DP']==counts['complete_PMF']==4*counts['worlds_recomputed'],'full changed-world baseline rule')
  need(counts['values_reused']==8*counts['worlds_reused'] and counts['PMF_reused']==4*counts['worlds_reused'],'unchanged-world reuse count')
  need(seen==set(refs),'all declared comparison inputs accounted')
  need('numpy' not in sys.modules and 'torch' not in sys.modules,'comparison is stdlib/Fraction only')
  for path in seen:read(Path(path),refs[path])
  for name,identity in apins.items():read(actor/name,identity)
  for name,identity in p['sources'].items():read(root/name,identity)
  output_index=out.json('QUALIFIED_BASELINE_INPUTS.json',dict(schema='hepta.originalast64.qualified-baselines.v1',
   source_protocol_sha256=protocol_sha,source_AST_identity=apins['SOURCE_AST_IDENTITY.json'],profile_sha256=seal['profile_sha256'],
   cases=qualified_cases,model_sha256=m['model_sha256'],worlds=64,states=28811,Actor_calls=57622,
   fit=0,teacher_maxDP=0,new_worlds=0,all_baseline_outputs_use_original_AST_actions=True,production_NDU_qualified=False))
  result.update(completed=True,qualified_inputs=output_index,old_reference_files_verified=len(seen),
   action_differences={a:sum(r['forward_comparison'][a]['action_differences'] for r in rows) for a in ARMS},
   forward_word_differences={a:sum(r['forward_comparison'][a]['word_differences'] for r in rows) for a in ARMS})
  out.json('ALL_CASE_SUMMARIES.json',rows)
 except BaseException as exc:
  result['completed']=False
  result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc(),
   active_case=case.get('output_name') if 'case' in locals() else None)
 result['value_core_counts']=dict(core.COUNTS);result['resources_before_final_writes']=stage_resources(entered)
 resources=result['resources_before_final_writes']
 if resources['CPU_seconds_including_interpreter_start']>240 or resources['wall_seconds']>430:
  result['completed']=False;result['resource_failure']=True
 out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),reads=sorted(opened),scope='before final metadata; Python audit, not OS sandbox'))
 out.json('RESULT.json',result);out.finish()
 final=stage_resources(entered);qualified=final['CPU_seconds_including_interpreter_start']<=240 and final['wall_seconds']<=430
 if result['completed'] and qualified:
  out.json('SEALED_QUALIFIED_BASELINES.json',dict(schema='hepta.originalast64.baseline-seal.v1',
   source_protocol_sha256=protocol_sha,manifest=manifest_identity(out),qualified_inputs=result['qualified_inputs'],
   counts=counts,resources_after_manifest=final,all_reference_files_verified=len(seen),
   original_checked64_not_modified=True,production_NDU_qualified=False))
 signal.alarm(0)
 print(json.dumps(dict(completed=result['completed'],resource_qualified=qualified,counts=counts,
  action_differences=result.get('action_differences'),resources=final,error=result.get('error'))),flush=True)
 return 0 if result['completed'] and qualified else 1

if __name__=='__main__':
 need(len(sys.argv)==3,'ROOT PROTOCOL_SHA required');sys.set_int_max_str_digits(50000)
 raise SystemExit(main(sys.argv[1],sys.argv[2]))
