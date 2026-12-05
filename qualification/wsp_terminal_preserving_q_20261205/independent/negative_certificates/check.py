"""Independent exact support-row verification. No producer imports or optimization."""
from fractions import Fraction as Q
from pathlib import Path
import gzip, hashlib, json, os, resource, struct, sys, time, traceback

ROOT=Path(__file__).resolve().parent
CHECKS=0
def check(ok,what):
 global CHECKS
 if not ok:raise AssertionError(what)
 CHECKS+=1
def sha(raw):return hashlib.sha256(raw).hexdigest()
def decode_word(raw):
 check(len(raw)==8,'IEEE word size');v=int.from_bytes(raw,'little')
 sign=-1 if v>>63 else 1;e=(v>>52)&2047;m=v&((1<<52)-1)
 check(e!=2047,'finite IEEE word')
 if e:m|=1<<52;power=e-1075
 else:power=-1074
 return Q(sign*m*(1<<power)) if power>=0 else Q(sign*m,1<<-power)
def words(hextext,n):
 raw=bytes.fromhex(hextext);check(len(raw)==8*n,'IEEE vector length')
 return [decode_word(raw[8*i:8*i+8]) for i in range(n)]
def main():
 start=time.perf_counter();os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 resource.setrlimit(resource.RLIMIT_CPU,(30,40));resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,)*2)
 plan_raw=(ROOT/'PLAN.json').read_bytes();plan=json.loads(plan_raw)
 check(len(sys.argv)==2 and sys.argv[1]==sha(plan_raw),'explicit plan identity')
 check(sha(Path(__file__).read_bytes())==plan['source_sha256'],'checker source pin')
 snapshots={}
 for name,pin in plan['inputs'].items():
  raw=Path(pin['path']).read_bytes();check(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'input '+name);snapshots[name]=raw
 report={'schema':'hepta.T-five-box-witness-independent.v1','status':'RUNNING','plan_sha256':sha(plan_raw),
         'model_forwards':0,'optimizer_calls':0,'new_candidates':0,'source_slice_readback_completed':False,
         'claim':'exact conditional proof of five fixed targets in the published sufficient T affine/margin/box systems',
         'source_provenance_scope':'Original608 parameter words are reread directly. Witness hidden/score/context bytes are verified algebraically against their frozen witness identities; original feature streams are not independently reread in this run.',
         'witnesses':[]}
 try:
  producer=json.loads(snapshots['producer_result']);con=json.loads(snapshots['construction_seal'])
  check(producer['status']=='COMPLETE_EXACT_PROPOSAL_REQUIRES_NATIVE' and producer['inputs_unchanged'],'complete fixed producer')
  check(producer['target_status_counts']=={'EXACT_FIXED_TARGET_INFEASIBLE':5,'EXACT_PROPOSAL_REQUIRES_NATIVE':14,'EXCLUDED_NON_SUBMIT_TARGET':6},'entire target map status')
  check(sha(snapshots['producer_plan'])==producer['plan_sha256']=='bd3c57c33d6d48ec4cca883f0a79d76e5aa64385520ae1ae8e6e87a5853f737e','original sealed plan')
  check(sha(snapshots['construction_seal'])==producer['construction_seal']['sha256'],'construction seal')
  model=json.loads(snapshots['trained_model'])
  check(sha(snapshots['trained_model'])=='608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937','actual trained model')
  net=model['network'];check(len(net['w2'])==4 and all(len(v)==48 for v in net['w2']) and len(net['b2'])==4,'true decoder dimensions')
  old_raw=b''.join(struct.pack('<d',x) for a in range(3) for x in net['w2'][a]+[net['b2'][a]])
  theta=words(old_raw.hex(),147);check(max(map(abs,theta))<1,'fixed old word magnitude')
  delta=Q(1,1<<20);eps=Q(1,1<<35)
  check(Q(97,1<<53)/(1-Q(97,1<<53))*Q(49*17)<eps,'declared 97-op bound fits epsilon')
  merged_contexts={}
  for index in (1,13,14,16,20):
   t=producer['targets'][index];neg=t['negative_certificate'];pin=neg['witness']
   compressed=snapshots['witness_'+str(index)]
   check(len(compressed)==pin['bytes'] and sha(compressed)==pin['sha256'],'compressed witness pin')
   raw=gzip.decompress(compressed);check(len(raw)==pin['uncompressed_bytes'] and sha(raw)==pin['uncompressed_sha256'],'original witness pin')
   w=json.loads(raw)
   check(w['schema']=='hepta.terminal-preserving.fixed-target-box-contradiction.v1' and w['plan_sha256']==producer['plan_sha256'],'witness domain')
   check(w['target_index']==index and w['target']==t['target'],'fixed target')
   check(w['construction_seal']==producer['construction_seal'] and w['old_q_f64le']==old_raw.hex(),'construction and real old words')
   check(Q(w['original_delta'])==delta and Q(w['epsilon'])==eps,'original margin and roundoff')
   lower=list(map(Q,w['lower']));upper=list(map(Q,w['upper']))
   check(lower==[Q(-16)]*147+[Q(0)]*147 and upper==[Q(16)]*294,'full box')
   check(w['inequality_count']==w['action_count']+295,'absolute-value and L1 rows count')
   contexts={}
   for sid_text,c in w['contexts'].items():
    sid=int(sid_text);rec=c['state_record'];loc=c['location']
    h=words(c['hidden_f64le'],48)+[Q(1)];scores=words(c['scores_f64le'],6)
    check(max(map(abs,h))<=1,'hidden tanh domain')
    check(rec['global_state_index']==sid and rec['native_state_index']==loc[1] and 0<=loc[0]<64 and loc[1]>=0,'context location')
    legal=rec['legal'];check(len(legal)==6 and all(type(v) is bool for v in legal),'legal action vector')
    baseline=max((a for a in range(6) if legal[a]),key=lambda a:(scores[a],-a))
    check(baseline==rec['baseline'],'actual old argmax')
    terminal=max((a for a in (0,4,5) if legal[a]),key=lambda a:(scores[a],-a))
    check(terminal==rec['fixed_terminal_winner'],'actual terminal winner')
    check(set(rec['actions'])=={str(a) for a in range(6) if legal[a]},'all declared legal actions')
    safe=[]
    for a in range(6):
     if not legal[a]:continue
     ar=rec['actions'][str(a)];lin=list(map(Q,ar['linear']));ndu=list(map(Q,ar['ndu_c0']))
     check(lin[0]<=lin[1] and ndu[0]<=ndu[1],'old advantage interval order')
     reasons=[]
     if a!=baseline:
      if a not in (4,5):reasons.append('NEW_NON_SUBMIT_ACTION_EXCLUDED')
      if lin[0]<0:reasons.append('LINEAR_LOWER_NEGATIVE')
      if ndu[0]<0:reasons.append('NDU_C0_LOWER_NEGATIVE')
     check(ar['exclusion_reasons']==reasons and ar['admitted']==(not reasons),'T set rule from fixed advantages')
     if not reasons:safe.append(a)
    check(safe==rec['safe_actions'] and baseline in safe,'fixed sufficient safe action set')
    affine={a:sum(theta[(a-1)*49+j]*h[j] for j in range(49)) for a in (1,2,3)}
    check(all(abs(affine[a]-scores[a])<=eps for a in (1,2,3)),'old native vs ideal Q error')
    contexts[sid]=(h,scores,rec,affine,loc)
    if sid in merged_contexts:check(merged_contexts[sid]==c,'shared context word identity')
    else:merged_contexts[sid]=c
   g=[Q(0)]*294;yb=Q(0);ysum=Q(0);seen=set();kinds={}
   check(len(w['rows'])==99==neg['support_rows'],'all support rows')
   for row in w['rows']:
    rid=row['index'];check(type(rid) is int and 0<=rid<w['inequality_count'] and rid not in seen,'support row identity');seen.add(rid)
    y=Q(row['weight']);check(y>0,'exact positive multiplier');ysum+=y
    desc=row['description'];kind=desc['kind'];kinds[kind]=kinds.get(kind,0)+1
    if kind in ('preservation','improvement'):
     check(rid<w['action_count'],'action row index class')
     sid=desc['state'];winner=desc['winner'];opponent=desc['opponent']
     h,scores,rec,affine,loc=contexts[sid]
     check(winner!=opponent and rec['legal'][winner] and rec['legal'][opponent],'support comparison legality')
     if kind=='preservation':
      check(winner==rec['baseline'] and opponent not in rec['safe_actions'],'necessary row of fixed T sufficient system')
     else:
      check(sid==t['target']['state'] and loc==[t['target']['ordinal'],0] and winner==t['target']['action'],'fixed target root comparison')
     coeff={}
     for a,sign in ((opponent,1),(winner,-1)):
      if a in (1,2,3):
       for j,hj in enumerate(h):
        col=49*(a-1)+j;coeff[col]=coeff.get(col,Q(0))+sign*hj
     coeff={j:v for j,v in coeff.items() if v}
     check(coeff,'not an immutable comparison')
     def ideal(a):return affine[a] if a in (1,2,3) else scores[a]
     nq=int(winner in (1,2,3))+int(opponent in (1,2,3))
     rhs=ideal(winner)-ideal(opponent)-delta-nq*eps
    else:
     check(kind=='auxiliary' and rid>=w['action_count'],'auxiliary type')
     aux=desc['auxiliary_index'];check(aux==rid-w['action_count'] and 0<=aux<=294,'auxiliary index')
     if aux<294:coeff={aux//2:Q(1 if aux%2==0 else -1),147+aux//2:Q(-1)};rhs=Q(0)
     else:coeff={j:Q(1) for j in range(147,294)};rhs=Q(128)
    check(coeff=={int(k):Q(v) for k,v in row['coefficients'].items()},'independent support A from words/rule')
    check(rhs==Q(row['original_rhs']),'original delta RHS; not internal doubled margin')
    for j,v in coeff.items():g[j]+=y*v
    yb+=y*rhs
   check(kinds=={'preservation':98,'improvement':1},'actual support composition')
   minimum=sum(g[j]*(lower[j] if g[j]>=0 else upper[j]) for j in range(294))
   K=minimum-yb
   check(g==list(map(Q,w['transpose_times_dual'])),'all 294 transpose coordinates')
   check(yb==Q(w['weighted_rhs']) and minimum==Q(w['minimum_on_box']) and ysum==Q(w['sum_weights']),'all exact scalar sums')
   check(K==Q(w['contradiction'])==Q(neg['contradiction']) and K>0 and neg['exact_infeasible'],'strict exact contradiction')
   report['witnesses'].append({'target_index':index,'target':t['target'],'support_rows':len(w['rows']),
    'support_contexts':len(contexts),'coefficient_dimension':294,'sum_y':str(ysum),'minimum_on_box':str(minimum),
    'weighted_rhs':str(yb),'contradiction_exact':str(K),'contradiction_display_only':float(K),
    'all_auxiliary_transpose_entries_zero':all(x==0 for x in g[147:]),'original_margin':str(delta),
    'strict_contradiction':True,'witness_compressed_sha256':sha(compressed),'witness_original_sha256':sha(raw)})
  check(len(merged_contexts)==302,'all distinct source contexts')
  report.update(status='PASS',distinct_contexts=302,support_rows=495,all_five_original_margin_infeasible=True)
 except BaseException as error:
  report.update(status='FAIL',error=repr(error),traceback=traceback.format_exc())
 finally:
  same=(ROOT/'PLAN.json').read_bytes()==plan_raw and sha(Path(__file__).read_bytes())==plan['source_sha256']
  for name,pin in plan['inputs'].items():same=same and Path(pin['path']).read_bytes()==snapshots[name]
  report['inputs_unchanged']=same
  if not same:report.update(status='FAIL',all_five_original_margin_infeasible=False,error='final input/source identity')
  report.update(checks=CHECKS,wall_seconds=time.perf_counter()-start,source_sha256=sha(Path(__file__).read_bytes()))
  raw=(json.dumps(report,sort_keys=True,indent=2)+'\n').encode()
  with (ROOT/'RESULT.json').open('xb') as f:f.write(raw)
  print(json.dumps({'status':report['status'],'checks':CHECKS,'wall_seconds':report['wall_seconds'],'result_sha256':sha(raw),'error':report.get('error')}))
 if report['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()

