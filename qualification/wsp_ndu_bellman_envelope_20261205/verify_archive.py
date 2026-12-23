"""Standard-library archive readback. Does not recompute physical-graph Bellman equations."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path, PurePosixPath
import gzip, hashlib, json, sys, time

ROOT=Path(__file__).resolve().parent
CHECKS=0
def check(ok,label):
 global CHECKS
 if not ok:raise AssertionError(label)
 CHECKS+=1
def sha(b):return hashlib.sha256(b).hexdigest()
def read(name):return (ROOT/name).read_bytes()
def js(name):return json.loads(read(name))
def band(v):return tuple(F(x) for x in v['exact'])
def native_number(v):
 n=int(v['numerator_hex'],16);d=v['denominator_u64'];e=v['binary_exponent']
 check(isinstance(d,int) and d>0 and isinstance(e,int),'native rational domain')
 return F(n*(1<<e),d) if e>=0 else F(n,d*(1<<-e))
def native_band(v):return (native_number(v['lo']),native_number(v['hi']))
def check_pin(raw,pin,label):
 check(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],label)
def payload(meta):
 name='producer/output/'+Path(meta['path']).name
 compressed=read(name);check_pin(compressed,meta,name)
 raw=gzip.decompress(compressed)
 check(len(raw)==meta['uncompressed_bytes'] and sha(raw)==meta['uncompressed_sha256'],name+' decompressed')
 lines=raw.splitlines()
 check(len(lines)==meta['json_lines'],name+' line count')
 return [json.loads(line) for line in lines]
def run():
 start=time.perf_counter()
 originals=js('receipts/ORIGINAL_FILES.json')
 check(originals['frozen_scientific_bytes_modified'] is False,'frozen status')
 for name,pin in originals['files'].items():check_pin(read(name),pin,'original '+name)
 check(len(originals['files'])==originals['originals_count'],'frozen file count')
 if (ROOT/'MANIFEST.json').exists():
  m=js('MANIFEST.json')
  for p in m['files']:
   raw=read(p['path']);check_pin(raw,p,'manifest '+p['path'])
   check(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==p['git_blob_sha1'],'Git blob '+p['path'])
  check({p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
        =={p['path'] for p in m['files']}|{'MANIFEST.json'},'complete manifest file set')
 p=js('producer/output/RESULT.json');a=js('independent/output/RESULT.json')
 check(sha(read('producer/output/RESULT.json'))=='91867e50ee82168deb42055fe9f142cec2c26a5e1e5962136bdd5a8c7ec40d78','producer result identity')
 check(sha(read('independent/output/RESULT.json'))=='a16b1c1531d39c02b76d9f149b49ffa9a16374b9634eaa9733f32bf3de7a701e','independent result identity')
 check(p['status']=='COMPLETE_FINITE_ENVELOPE' and p['complete_envelope'] and p['inputs_unchanged'],'producer complete')
 check(a['status']=='PASS' and a['all_certificates_verified'] and a['inputs_unchanged'],'independent complete')
 check(a['check_count']==6391045 and p['aggregate']==a['verified_aggregate'],'independent aggregate identity')
 check(p['model_forwards']==p['gradient_steps']==p['LP_calls']==p['new_draws']==0,'no new model or fit')
 check(p['policy_dynamic_programs_completed']==p['policy_dynamic_programs_started']==64,'policy optimization accounted')
 check(len(p['worlds'])==len(a['worlds'])==64,'full 64 worlds')
 plan=js('producer/PLAN.json')
 check(sha(read('producer/PLAN.json'))==p['plan_sha256'],'producer plan receipt')
 for name,pin in plan['sources'].items():check_pin(read('producer/'+name),pin,'source '+name)
 check_pin(read('producer/SCIENCE_PROTOCOL.json'),plan['science_protocol'],'science protocol')
 protocol=js('producer/SCIENCE_PROTOCOL.json');im=js('INPUT_GRAPH_MANIFEST.json')
 check(im['graph_calls']==protocol['old_graph_calls'] and len(im['graph_calls'])==32,'all external graph pins')
 check(sha(read('inputs/PR8034_RAW_EVIDENCE_MANIFEST.json'))==im['prior_raw_manifest_sha256'],'old graph manifest')
 old={v['path']:v for v in js('inputs/PR8034_RAW_EVIDENCE_MANIFEST.json')['files'].values()}
 for i,c in enumerate(im['graph_calls']):
  check(c['ordinals']==[2*i,2*i+1],'graph ordinal pair')
  for kind in ('request','response'):
   pin=c[kind];check(all(old[pin['path']][k]==pin[k] for k in ('bytes','sha256')),'retained source pin')
 prior_gz=read(im['prior_result']['stored_path'])
 check(len(prior_gz)==im['prior_result']['compressed_bytes'] and sha(prior_gz)==im['prior_result']['compressed_sha256'],'prior compressed identity')
 prior_raw=gzip.decompress(prior_gz);check_pin(prior_raw,im['prior_result'],'prior original identity');prior=json.loads(prior_raw)
 check(prior['inputs_unchanged'] and prior['joint_finite_TRAIN_reference_qualified'] and len(prior['worlds'])==64,'prior complete qualification')
 totals=Counter();means={k:[F(0),F(0)] for k in ('optimal','baseline','joint91','gap_baseline','gap_joint91')}
 lower={'baseline':F(0),'joint91':F(0)};negative_lower=Counter()
 first=None
 for ordinal,(w,aw,pw) in enumerate(zip(p['worlds'],a['worlds'],prior['worlds'])):
  check(w['ordinal']==aw['ordinal']==pw['ordinal']==ordinal,'world identity')
  check(w['public_sha256']==pw['public_sha256'],'world public binding')
  check(js(f'producer/output/{ordinal:02d}.RESULT.json')==w,'full per-world result identity')
  start_record=js(f'producer/output/{ordinal:02d}.STARTED.json')
  check(start_record['ordinal']==ordinal and start_record['native_states']==w['native_states'] and start_record['augmented_states']==w['augmented_states'],'start record coverage')
  rows=payload(w['certificate']);head=rows.pop(0)
  check(head['schema']=='hepta.train64.finite-ndu-bellman-rows.v1' and head['ordinal']==ordinal and head['public_sha256']==w['public_sha256'] and head['environment_graph_sha256']==w['environment_graph_sha256'],'certificate header')
  check(head['columns']==['native_index','cost_raw','lower_action','G_L','G_U','baseline_L','baseline_U'],'certificate schema')
  table={};counts={i:Counter() for i in range(w['native_states'])};zero=set();previous=None
  for row in rows:
   check(len(row)==7,'complete row fields');i,c,act=row[:3]
   check(type(i) is int and 0<=i<w['native_states'] and type(c) is int and c>=0 and type(act) is int and 0<=act<6,'row integer domain')
   key=(i,c);check(previous is None or previous<key,'ordered distinct domain');previous=key
   vals=tuple(F(x) for x in row[3:]);gl,gu,bl,baseline_upper=vals
   check(-1<=gl<=gu<=1 and -1<=bl<=baseline_upper<=1,'bounded ordered certificate intervals')
   table[key]=(act,*vals);counts[i][act]+=1
   if c==0:zero.add(i)
  check(len(rows)==len(table)==w['augmented_states']==aw['augmented_states'],'complete rows')
  check(zero==set(range(w['native_states'])),'every native State seeded zero')
  check(max(c for _,c in table)==w['maximum_cumulative_cost_raw'],'maximum cost')
  root=table[0,0];check(root[0]==w['root_lower_action'],'root selected action')
  opt=band(w['optimal_value_envelope']);base=band(w['baseline_value']);joint=band(w['joint91_value'])
  check(tuple(root[1:3])==opt==tuple(map(F,aw['root_envelope_exact'])),'root envelope')
  check(tuple(root[3:5])==base==tuple(map(F,aw['baseline_exact']))==native_band(pw['ndu_native_quality']['root_baseline_value']),'baseline exact parity')
  check(joint==tuple(map(F,aw['joint91_exact']))==native_band(pw['ndu_native_quality']['root_candidate_value']),'joint91 prior exact')
  diag=payload(w['diagnostics']);dh=diag.pop(0);check(dh=={'schema':'hepta.train64.finite-cost-action-diagnostic.v1','ordinal':ordinal},'diagnostic header')
  check(len(diag)==w['native_states']==aw['native_states'],'all native diagnostics')
  varying=strictstates=pairs=0;worldfirst=None
  for i,d in enumerate(diag):
   check(d['native_state_index']==i and d['cost_contexts']==sum(counts[i].values()),'diagnostic row coverage')
   check(d['lower_action_counts']==[[act,counts[i][act]] for act in sorted(counts[i])],'action counts from actual rows')
   check(d['lower_action_varies_with_cost']==(len(counts[i])>1),'cost dependence')
   strict=dict(d['strict_optimal_action_counts'])
   check(all(0<n<=counts[i][act] for act,n in strict.items()),'declared strict counts subset')
   paircount=sum(strict[x]*strict[y] for x in strict for y in strict if x<y)
   check(paircount==d['strict_incompatible_cost_pairs'],'strict pair arithmetic')
   varying+=int(d['lower_action_varies_with_cost']);strictstates+=int(paircount>0);pairs+=paircount
   witness=d['first_lexicographic_strict_incompatible_pair']
   check((witness is not None)==(paircount>0),'strict witness presence')
   if witness:
    check(len(witness)==2 and witness[0]['cost_raw']<witness[1]['cost_raw'] and witness[0]['action']!=witness[1]['action'],'two distinct strict contexts')
    for point in witness:
     c=point['cost_raw'];act=point['action'];r=table[i,c];b={v[0]:(F(v[1]),F(v[2])) for v in point['action_bounds_exact']}
     check(len(b)==len(point['action_bounds_exact']) and act in b and r[0]==act,'witness action/domain')
     check(b[act][0]==r[1] and b[act][1]<=r[2] and all(b[act][0]>v[1] for a1,v in b.items() if a1!=act),'saved strict bound inequalities')
    if worldfirst is None:worldfirst=(i,witness)
  check((varying,strictstates,pairs)==(w['states_with_lower_action_cost_dependence'],w['states_with_strict_incompatible_cost_optima'],w['strict_incompatible_cost_pairs']),'diagnostic totals')
  check((varying,strictstates,pairs)==(aw['states_with_cost_dependence'],aw['states_with_strict_cost_conflict'],aw['strict_cost_pairs']),'independent diagnostic identity')
  wc=w['first_strict_cost_conflict']
  check((wc is None)==(worldfirst is None),'world witness presence')
  if wc:
   check((wc['native_state_index'],wc['pair'])==worldfirst,'first per-world witness')
   if first is None:first={'ordinal':ordinal,**wc}
  totals.update(native=w['native_states'],augmented=w['augmented_states'],varying=varying,strict_states=strictstates,strict_pairs=pairs)
  for label,v in [('optimal',opt),('baseline',base),('joint91',joint)]:
   for j in (0,1):means[label][j]+=v[j]/64
  for label,ref in [('baseline',base),('joint91',joint)]:
   gap=(max(F(0),opt[0]-ref[1]),max(F(0),opt[1]-ref[0]))
   check(gap==band(w['optimal_minus_'+label+'_gap']),'optimal gap only truncation')
   for j in (0,1):means['gap_'+label][j]+=gap[j]/64
   v=opt[0]-ref[1];check(v==F(w['lower_policy_minus_'+label+'_guaranteed_lower']['exact']),'untruncated lower-policy guarantee')
   lower[label]+=v/64;negative_lower[label]+=int(v<0)
 agg=p['aggregate']
 check((totals['native'],totals['augmented'],totals['varying'],totals['strict_states'],totals['strict_pairs'])==(29215,199931,43,43,302),'complete final totals')
 check(first==agg['first_lexicographic_strict_cost_conflict'],'fixed first conflict')
 for label,key in [('optimal','mean_optimal_value_envelope'),('baseline','mean_baseline_value'),('joint91','mean_joint91_value'),('gap_baseline','mean_optimal_minus_baseline_gap'),('gap_joint91','mean_optimal_minus_joint91_gap')]:
  check(tuple(means[label])==band(agg[key]),'exact mean '+label)
 for label in lower:check(lower[label]==F(agg['mean_lower_policy_minus_'+label+'_guaranteed_lower']['exact']),'exact lower mean '+label)
 cor=js('independent/COST_OBSERVATION_COROLLARY_RESULT.json')
 check(cor['witness']==first and cor['parent_audit_sha256']==sha(read('independent/output/RESULT.json')),'corollary same fixed witness')
 left,right=first['pair'];bounds=[{r[0]:(F(r[1]),F(r[2])) for r in p1['action_bounds_exact']} for p1 in (left,right)]
 cont={1,2,3}
 d0=bounds[0][left['action']][0]-max(v[1] for act,v in bounds[0].items() if act not in cont)
 d1=bounds[1][right['action']][0]-max(v[1] for act,v in bounds[1].items() if act in cont)
 check(d0>0 and d1>0,'strict grouped gaps')
 for key,value in [('context0_outside_continuation_regret_lower',d0),('context1_inside_continuation_regret_lower',d1),('deterministic_simultaneous_context_worst_regret_lower',min(d0,d1)),('randomized_simultaneous_context_worst_regret_lower',d0*d1/(d0+d1)),('minimizer_of_two_affine_lower_bounds_continuation_probability',d0/(d0+d1))]:
  check(F(cor[key]['exact'])==value,'exact corollary '+key)
 return {'schema':'hepta.bellman.archive-readback.v1','status':'PASS','checks':CHECKS,'worlds':64,
 'native_states':29215,'certificate_rows':199931,'diagnostic_rows':29215,'cost_dependent_states':43,'strict_cost_pairs':302,
 'lower_policy_negative_lower_guarantee_roots':dict(negative_lower),'source_sha256':sha(Path(__file__).read_bytes()),
 'full_graph_Bellman_recomputed':False,'previous_independent_full_graph_check_count':a['check_count'],
 'new_model_forwards':0,'new_policy_optimization':0,'new_gradient_steps':0,'new_LP_calls':0,
 'wall_seconds':time.perf_counter()-start,'scope':'archive byte/row/aggregate/corollary readback; raw-graph interval enclosures rely on retained completed independent proof'}
if __name__=='__main__':
 result=run()
 raw=(json.dumps(result,sort_keys=True,indent=2)+'\n').encode()
 if len(sys.argv)==2:
  with Path(sys.argv[1]).open('xb') as f:f.write(raw)
 print(raw.decode(),end='')

