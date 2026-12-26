"""Independent saved-data certificate verifier; no author imports, Actor/head, fresh Q or DP."""
from pathlib import Path
from fractions import Fraction as F
import collections,datetime,gzip,hashlib,json,math,os,resource,struct,time,zipfile
B=Path('/workspace/scratch/4f65de059a71');S=B/'owner_inputs/bp4_shared_representation_preparation';E=S/'execution_v1';W=E/'worker'
R=B/'pocket4_audit/bp4_representation_protocol_review';O=R/'postexecution_v1'
KEY='wsp4f65-bp4-representation-saved-certificate-independent-20261221-v1'
PSHA='ac69607869f70fc6d2e3c37da64acb597c35c7bc45d2230a92b134e92cc1834e'
PARENT='0f5997258a0732270f4f6bd993c8033abd1517cd2c662b9e48249a42e84884cb'
WORKER='763858246e8253ff209ee8b0a0d31fa47e0f058d3db9ef0f3781e6d0187ea162'
SUMMARY='8c72437b68425b1d8c9b92a6843961532f81d3d0adf3baa2f63f95f6140b9b5a'
def need(x,m):
 if not x:raise RuntimeError(m)
def read(p):return json.loads(p.read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 b=p.read_bytes();return dict(path=str(p),bytes=len(b),sha256=digest(b))
def verify(v,base=None):
 q=Path(v['path']) if base is None else base/v['path'];a=pin(q)
 need(a['bytes']==v['bytes']and a['sha256']==v['sha256'],'immutable pin '+str(q));return a
def save(p,d):
 raw=(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
 with p.open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
def gz(p):return json.loads(gzip.decompress(p.read_bytes()))
c=time.process_time();w=time.monotonic();os.sched_setaffinity(0,{8});os.nice(15);resource.setrlimit(resource.RLIMIT_CPU,(120,121));resource.setrlimit(resource.RLIMIT_AS,(2<<30,2<<30))
O.mkdir();save(O/'CLAIM.json',dict(key=KEY,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),no_scientific_replay=True))
p=read(S/'PROTOCOL_FROZEN.json');parent=read(E/'PARENT_RESULT.json');worker=read(W/'RESULT.json');summary=read(W/'REPRESENTATION_RANGE_SUMMARY.json')
for path,sha in [(S/'PROTOCOL_FROZEN.json',PSHA),(E/'PARENT_RESULT.json',PARENT),(W/'RESULT.json',WORKER),(W/'REPRESENTATION_RANGE_SUMMARY.json',SUMMARY)]:need(pin(path)['sha256']==sha,'author terminal identities')
need(parent['scientific_completed']is True and worker['scientific_completed']is True,'complete author run')
need(parent['scientific_key']==worker['scientific_key']==p['scientific_key'],'single author key')
t=parent['terminal'];need(t['reaped']is True and type(t['exit_code'])is int and t['exit_code']==0 and t['timed_out']is False and t['term_sent']is False and t['kill_sent']is False and t['error']is None,'clean actual terminal')
need(parent['terminal_admission']=={'errors':[],'passed':True,'unknown_partial_work':False},'no unknown terminal')
entry=read(E/'ENTRY_RESULT.json')
for counts in [parent['worker_counts'],worker['counts'],entry['worker_counts']]:
 need(type(counts)is dict and set(counts)==set(p['expected_counts']) and all(type(v)is int and v>=0 for v in counts.values()) and counts==p['expected_counts'],'three exact count contracts')
need(worker['summary']==summary and not worker['errors']and not worker['partial_streams']and not worker['denied_events'],'saved summary and successful worker')
need(parent['input_source_bytes_unchanged']is True and parent['automatic_retry']is False and parent['new_deployment_admission']is False,'immutable nonpromotion run')
pins=[]
for q in list(p['source_pins'].values())+p['all_input_pins']+p['control_dependency_pins']+[p['Python_binary']]:pins.append(verify(q))
filepins=[]
for v in parent['files_before_parent_result']:filepins.append(verify(v,E))
man=read(W/'OUTPUT_MANIFEST.json');need(man['manifest_excludes_itself']is True and man['partial_streams']=={},'complete output manifest')
need(sum(x['bytes']for x in man['files'])==man['total_recorded_bytes'],'output total bytes')
manifest_by={x['path']:x for x in man['files']};need(len(manifest_by)==len(man['files']),'unique output paths')
for v in man['files']:
 need(not Path(v['path']).is_absolute()and '..'not in Path(v['path']).parts,'contained recorded output')
 verify(v,W)
events=[json.loads(x)for x in (W/'EVENTS.jsonl').read_bytes().splitlines()]
need(events[-1]['kind']=='TERMINAL'and events[-1]['scientific_completed']is True and events[-1]['counts']==p['expected_counts'],'last durable event')
need(sum(x['kind']=='CASE_BEGIN'for x in events)==sum(x['kind']=='CASE_COMPLETE'for x in events)==177,'177 paired world intents')
support=read(S/'SUPPORT_BINDING.json');roles=support['input_roles'];need(len(support['cases'])==177,'177 bound cases')
meta=gz(W/'H48_exact_words/GROUP_METADATA.json.gz');tickmeta=gz(W/'H48_exact_words_and_tick/GROUP_METADATA.json.gz')
need(len(meta)==len(tickmeta)==48139,'both group extents')
laws=('independent','learned');acts=(1,2,3,4,5);spans={};serialized={};stats=collections.Counter()
for li,law in enumerate(laws):
 for a in acts:
  rel=law+'_action'+str(a)+'_RANGES.json.gz';a_bytes=(W/'H48_exact_words'/rel).read_bytes();b_bytes=(W/'H48_exact_words_and_tick'/rel).read_bytes()
  need(a_bytes==b_bytes,'identical refinement range bytes '+rel);obj=json.loads(gzip.decompress(a_bytes))
  need(obj['columns']==['group','legal_members','min_exact','max_exact','min_witness','max_witness'],'range columns')
  table={};last=-1
  for row in obj['rows']:
   gid,n,lo,hi,low,high=row;need(type(gid)is int and gid>last and type(n)is int and n>0,'ordered positive span');last=gid
   need(len(low)==len(high)==4 and low[3]==high[3]==law,'law witnesses');l,h=F(lo),F(hi);need(l<=h,'ordered rational extrema')
   table[gid]=[n,l,h,low,high,0,None,None];stats['saved_range_endpoint_Fraction_decodes']+=2
  spans[(law,a)]=table;serialized[(law,a)]=obj['rows'];stats['single_law_range_records']+=len(table)
hid={};group_counts=collections.Counter();ticks=collections.defaultdict(set);hsha={};qseen=0
with zipfile.ZipFile(roles['INPUT_BUNDLE']['path'])as z:
 for rec in support['cases']:
  ordinal=rec['ordinal'];n=rec['states'];raw=z.read(rec['world']['name'])
  need(len(raw)==rec['world']['bytes']and digest(raw)==rec['world']['sha256'],'world member bytes')
  world=json.loads(gzip.decompress(raw));stats['saved_world_JSON_parses']+=1
  need(len(world['states'])==len(world['masks'])==n and world['root']==rec['root'],'world shape')
  h=gzip.decompress(Path(rec['H48']['path']).read_bytes());need(len(h)==n*384,'full original hidden')
  prefix=W/'members'/('%03d_%s'%(ordinal,rec['case_id']))
  m1=(prefix/'H48_exact_words.u32le').read_bytes();m2=(prefix/'H48_exact_words_and_tick.u32le').read_bytes()
  need(m1==m2 and len(m1)==4*n,'identical complete two mapping files');ids=struct.unpack('<%dI'%n,m1);stats['mapping_file_bytes_compared']+=2*len(m1);stats['mapping_files_checked']+=2
  q={}
  for law in laws:
   obj=gz(Path(rec['reference_Q'][law]['path']));need(obj['case_id']==rec['case_id']and obj['law']==law and obj['reference']=='saved BP4 fixed policy'and len(obj['Q'])==n,'saved Q identity');q[law]=obj['Q'];stats['saved_Q_JSON_parses']+=1
  for i in range(n):
   hb=h[384*i:384*(i+1)];tick=world['states'][i]['tick'];mask=world['masks'][i]
   need(type(tick)is int and 0<=tick<=6 and len(mask)==6 and all(type(x)is bool for x in mask),'original clock/legal mask')
   words=struct.unpack('<48Q',hb);need(all((x&0x7fffffffffffffff)<=0x3ff0000000000000 for x in words),'finite bounded H words')
   stats['hidden_F64_word_bit_checks']+=48;stats['saved_H_rows']+=1;stats['uncompressed_H_bytes']+=384
   gid=hid.get(hb)
   if gid is None:gid=len(hid);hid[hb]=gid;hsha[gid]=digest(hb)
   need(ids[i]==gid,'first occurrence exact byte grouping')
   group_counts[gid]+=1;ticks[gid].add(tick)
   for law in laws:
    need(len(q[law][i])==6,'six-action saved Q row')
    for a in acts:
     rawq=q[law][i][a];stats['legal_mask_Q_None_checks']+=1
     need((rawq is None)==(not mask[a]),'mask/target missingness')
     if rawq is None:continue
     need(type(rawq)is str,'saved exact target string')
     v=F(rawq);stats['source_Q_Fraction_decodes']+=1;s=spans[(law,a)][gid]
     need(s[1]<=v<=s[2],'all source values contained in recorded min/max');stats['source_Q_endpoint_inequalities']+=2;s[5]+=1
     if v==s[1]and s[6]is None:s[6]=[ordinal,i,tick,law]
     if v==s[2]and s[7]is None:s[7]=[ordinal,i,tick,law]
need(len(hid)==48139 and stats['saved_H_rows']==76984 and stats['source_Q_Fraction_decodes']==424364,'complete original support')
for i,(a,b)in enumerate(zip(meta,tickmeta)):
 expected=dict(group=i,H48_sha256=hsha[i],members=group_counts[i],ticks=sorted(ticks[i]),parent_H_group=None)
 need(a==expected,'full H group metadata')
 expected['parent_H_group']=i;need(b==expected and len(ticks[i])==1,'clock gives no refinement on observed support')
for table in spans.values():
 for gid,s in table.items():need(s[5]==s[0]and s[6]==s[3]and s[7]==s[4],'counts and both first attaining witnesses')
stats['single_law_extrema_attainment_checks']=2*sum(len(t)for t in spans.values())
def summarize(rows):
 total=conflicts=values=badvalues=0;gap=F(0);worst=None
 for gid,n,lo,hi,low,high in rows:
  lo,hi=F(lo),F(hi);stats['summary_endpoint_Fraction_decodes']+=2;delta=hi-lo;total+=1;values+=n
  if delta>0:conflicts+=1;badvalues+=n
  if worst is None or delta>gap:gap=delta;worst=dict(group=gid,min_exact=str(lo),max_exact=str(hi),min_witness=low,max_witness=high)
 return dict(groups_with_legal_values=total,legal_target_values=values,conflicting_groups=conflicts,legal_values_in_conflicting_groups=badvalues,maximum_target_range_exact=str(gap),necessary_uniform_error_lower_bound_exact=str(gap/2),necessary_uniform_error_lower_bound_float_for_display=float(gap/2),worst=worst)
for law in laws:
 for a in acts:
  expected=summarize(serialized[(law,a)])
  for part in ('H48_exact_words','H48_exact_words_and_tick'):need(summary[part]['per_law'][law][str(a)]==expected,'single-law global summary')
for a in acts:
 rel='both_laws_action%d_RANGES.json.gz'%a;raw=(W/'H48_exact_words'/rel).read_bytes();need(raw==(W/'H48_exact_words_and_tick'/rel).read_bytes(),'same joint ranges under actual refinement')
 obj=json.loads(gzip.decompress(raw));need(obj['columns']==['group','legal_law_values','min_exact','max_exact','min_witness','max_witness']and obj['stronger_joint_fit_target']is True,'joint target scope')
 left,right=spans[('independent',a)],spans[('learned',a)];need(set(left)==set(right),'same legal group domain by law')
 need([x[0]for x in obj['rows']]==sorted(left),'all joint groups')
 for row in obj['rows']:
  gid,n,lo,hi,low,high=row;x,y=left[gid],right[gid]
  L=x if x[1]<=y[1]else y;H=x if x[2]>=y[2]else y
  need(row==[gid,x[0]+y[0],str(L[1]),str(H[2]),L[3],H[4]],'exact joint union of law extrema')
  stats['joint_range_union_checks']+=1
 expected=summarize(obj['rows'])
 for part in ('H48_exact_words','H48_exact_words_and_tick'):need(summary[part]['joint_two_law'][str(a)]==expected,'joint summary')
need(summary['refinement_range_checks']==sum(len(t)for t in spans.values())==272978,'full refinement range equality count')
need(summary['case_metadata']==[{k:r[k]for k in ('ordinal','case_id','source_group_key','states','root')}for r in support['cases']],'177 case ordinals')
for part in ('H48_exact_words','H48_exact_words_and_tick'):
 need(summary[part]['groups']==48139 and summary[part]['members']==76984 and summary[part]['groups_spanning_multiple_ticks']==0,'summary group counts')
author_cpu=parent['parent_CPU_seconds']+t['child_CPU_seconds']
report=dict(schema='wsp.independent.bp4.representation.saved-certificate-review.v1',review_status='PASS_SAVED_REPRESENTATION_CERTIFICATES',review_key=KEY,protocol_sha256=PSHA,author_parent_sha256=PARENT,author_worker_sha256=WORKER,author_summary_sha256=SUMMARY,
checks=dict(frozen_pin_entries=len(pins),recorded_parent_file_entries=len(filepins),worker_output_files=len(man['files']),author_original_event_lines=len(events),strict_terminal_and_counts=True,all_group_rows_and_extrema_verified=True,complete_tick_partition_equals_H_partition=True),
independent_work=dict(stats),reported_author_cost=dict(parent_CPU_seconds=parent['parent_CPU_seconds'],child_CPU_seconds=t['child_CPU_seconds'],total_CPU_seconds=author_cpu,parent_wall_seconds=parent['parent_wall_seconds'],worker_CPU_included_not_added=worker['worker_process_cpu_total_seconds']),
findings=dict(groups=48139,states=76984,cross_tick_H_groups=0,single_law_max_error_lower_bound_exact='3/36028797018963968',
single_law_conflicting_groups_Q1_Q2_Q3=[3037,1303,1552],single_law_terminal_conflicts=0,
joint_two_law_bounds={str(a):summary['H48_exact_words']['joint_two_law'][str(a)]['necessary_uniform_error_lower_bound_exact']for a in acts}),
scope=['All targets and H are previously saved exposed BP4 artifacts; no fresh Q, model/head, Actor, DP, training, solver, native or candidate.',
'For fixed input, triangle inequality requires max absolute fitting error at least half the saved target span. This is a necessary condition for an arbitrary deterministic readout, not feasibility of a shared linear head.',
'Observed H groups already have one tick each, so adding tick has no partition effect on this support. No clock-separation benefit demonstrated.',
'Per-law tiny differences are verified but their origin has not been traced; no numerical-error attribution or material representation defect inferred.',
'Joint-law conflict is a simultaneous fit requirement without law conditioning; worst endpoints can be the same state under different laws. It is not a same-law aliasing defect or model-quality gain.',
'No exact-score or NumPy policy/value feasibility or NDU deployment claim; retained B49 rejections unchanged.'],
review_cost=dict(CPU_seconds=time.process_time()-c,wall_seconds=time.monotonic()-w,peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,author_imports=0,fresh_Q_Actor_DP_head_solver_training_native_candidate_calls=0,unmeasured_interactive_reads_not_zero=True))
save(O/'INDEPENDENT_EXECUTION_REVIEW.json',report);save(O/'VERIFIED_FILE_IDENTITIES.json',dict(input_pins=pins,author_recorded_files=filepins))
print(json.dumps(dict(result=pin(O/'INDEPENDENT_EXECUTION_REVIEW.json'),review_CPU_seconds=report['review_cost']['CPU_seconds'],author_CPU_seconds=author_cpu,work=dict(stats)),sort_keys=True))

