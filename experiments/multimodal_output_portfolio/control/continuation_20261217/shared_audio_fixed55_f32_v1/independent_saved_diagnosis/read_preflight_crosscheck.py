"""Saved JSON and exact arithmetic only. No imports of scientific programs."""
import array, hashlib, json, pathlib, resource, signal, sys, time
from fractions import Fraction as F
BASE=pathlib.Path('/workspace/scratch/722d298732ac/.audit_tmp')
OUT=pathlib.Path('/workspace/library-files/.scratch/hepta-private-ci-722d298732ac/fixed55_saved_diagnosis_v1')
resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
resource.setrlimit(resource.RLIMIT_CPU,(10,11))
resource.setrlimit(resource.RLIMIT_FSIZE,(2<<20,2<<20))
signal.alarm(20); started=time.monotonic(); checks=[]; inputs={}; originals={}
def ck(name,passed):
 checks.append({'name':name,'passed':bool(passed)})
 if not passed: raise ValueError(name)
def get(rel,expected=None):
 raw=(BASE/rel).read_bytes(); sha=hashlib.sha256(raw).hexdigest()
 if expected is not None: ck('input SHA '+rel,sha==expected)
 inputs[rel]={'bytes':len(raw),'sha256':sha,'computed_git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()}
 originals[rel]=raw
 return json.loads(raw)
def rat(x):return F(int(x[0]),int(x[1]))
def pair(x):return [str(x.numerator),str(x.denominator)]
P=get('fixed55_saved_preflight_recovered_v1/FIXED55_RAW_SAVED_DATA_REPORT.json','de668a6a05c164329642fd7066f6e92baedfb7ed79ec88f9eaa463644469d148')
W=get('fixed55_saved_preflight_recovered_v1/FIXED55_BIAS_WORDS.json','0e889fd7873dbb72ac13ae50556eda37549a49ebf4af256b66f1f16100469369')
N=get('shared_audio_fixed55_f32_v1/FIXED55_NEW_WORDS.json','b2db6c478e0750d4deccacbcf8825c1c1666bdb72d8332c0aee587c2400bc6de')
R='shared_audio_fixed55_f32_v1/actual_primary_root/'
Q=get(R+'run_01/quality_measures.json','7750b7b4ea3a8771f64f77d1d305c940c0834523c8ce42892aa8203c1eb0cd65')
B=get(R+'run_01/head2_bias_changes.json','86f7b93371b7efb41acd6e29a019982d5c5147f92eaaae2149fea6df1b6dcd2a')
V=get(R+'run_01/verification.json','122b3cf4a3a8cac77a82be8e417d1c87b0efdc5ee4f0701307b9f63843a6e0e1')
C=get(R+'carrier/COLLECTION.json'); L=get(R+'carrier/RECEIPT.json')
ck('preflight retains prospective scope',not P['actual_full_PCM_realization_verified'] and P['new_scientific_acceptance'] is None and not P['strict_CE_computed'])
ck('same incumbent',P['current_checkpoint_sha256']==W['baseline_checkpoint_sha256']==N['baseline_checkpoint_sha256']==B['old_sha256']=='677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8')
ck('same candidate identity',W['candidate_checkpoint_sha256_from_byte_patch_only']==N['candidate_full_checkpoint_sha256_reported_by_completed_local_byte_reader']==B['candidate_sha256']==V['candidate_checkpoint_sha256'])
ck('same 55 coefficients',P['signed_coefficients55']==N['signed_coefficients55'] and len(P['signed_coefficients55'])==64)
ck('same nine excluded pairs',P['zeroed_residual_pair_indices']==N['rejected_pair_indices']==W['retained_failed_pair_indices']==[1,2,16,20,25,34,36,50,52])
ck('same realized norm and minimum',P['minimum_occurrence_SSE_gain']==V['realized_D_min']==-1415790 and P['PCM_residual_norm_squared']==N['pcm_norm_squared']==4137146)
actual_words={r['coordinate']:r for r in B['rows']}
new_words={r['coordinate']:r for r in N['changes']}
ck('110 distinct actual words',len(actual_words)==len(new_words)==len(W['changed_words'])==110)
z=[0]*16000
for r in W['changed_words']:
 i=r['coordinate']; a=actual_words[i]; n=new_words[i]
 ck('word identity '+str(i),a['byte_offset']==r['checkpoint_byte_offset']==n['checkpoint_byte_offset'] and a['old_f32_hex']==r['old_f32_le_hex'] and a['new_f32_hex']==r['candidate_f32_le_hex']==n['candidate_f32_le_hex'] and r['residual_pcm']==n['residual_pcm'])
 z[i]=r['residual_pcm']
az=array.array('h',z)
if sys.byteorder!='little':az.byteswap()
ck('whole residual byte identity',len(az.tobytes())==32000 and hashlib.sha256(az.tobytes()).hexdigest()==N['residual_i16le_sha256'])
ck('residual exact norm',sum(v*v for v in z)==P['PCM_residual_norm_squared']==2*sum(d*d for d in P['signed_coefficients55']))
ck('15 original bin sums',all(sum(z[(16000*k)//15:(16000*(k+1))//15])==0 for k in range(15)))
K=16000*65535**2; rows=[]
ck('152 saved occurrences',len(P['occurrences'])==152 and len({(x['context'],x['occurrence']) for x in P['occurrences']})==152)
for c in range(8):
 os=[x for x in P['occurrences'] if x['context']==c]; old=Q['baseline']['contexts'][c]; new=Q['candidate']['contexts'][c]; pr=P['contexts'][c]
 ck('context identity '+str(c),len(os)==19 and old['video_id']==new['video_id']==pr['video_id'] and all(x['video_id']==pr['video_id'] for x in os) and [x['occurrence'] for x in os]==list(range(19*c,19*(c+1))))
 ck('context occurrence count '+str(c),all(type(x['count']) is int and x['count']>=0 for x in os) and sum(x['count'] for x in os)==1024)
 for x in os:
  ck('saved SSE arithmetic '+str(c)+':'+str(x['occurrence']),x['SSE0']-x['hypothetical_SSE55']==x['SSE_gain'] and 1-F(x['SSE0'],K)==rat(x['old_quality']) and 1-F(x['hypothetical_SSE55'],K)==rat(x['hypothetical_quality']) and x['all15_integer_bin_sums_preserved'])
 weighted_gain=sum(x['count']*x['SSE_gain'] for x in os)
 ck('actual audio delta matches saved prediction '+str(c),F(weighted_gain,1024*K)==rat(new['policy_weighted_quality'][2])-rat(old['policy_weighted_quality'][2]))
 for m in range(4):
  v=pr['four_means'][m]
  ck('all four actual means match '+str(c)+':'+str(m),rat(v['current677d'])==rat(old['policy_weighted_quality'][m]) and rat(v['hypothetical55'])==rat(new['policy_weighted_quality'][m]))
 rows.append({'context':c,'video_id':pr['video_id'],'occurrences':19,'negative_occurrences':sum(x['SSE_gain']<0 for x in os),'positive_occurrences':sum(x['SSE_gain']>0 for x in os),'zero_occurrences':sum(x['SSE_gain']==0 for x in os),'minimum_gain':min(x['SSE_gain'] for x in os),'maximum_gain':max(x['SSE_gain'] for x in os),'negative_occurrence_indices':[x['occurrence'] for x in os if x['SSE_gain']<0],'weighted_gain_sum':weighted_gain,'ownlaw_audio_delta':pair(F(weighted_gain,1024*K)),'all_actual_four_means_match':True})
ck('19 negatives belong only to training P06_02',sum(x['negative_occurrences'] for x in rows)==P['negative_occurrence_SSE_gains']==19 and rows[0]['negative_occurrences']==19 and all(x['negative_occurrences']==0 for x in rows[1:]))
ck('minimum occurrence exact',min(x['SSE_gain'] for x in P['occurrences'])==-1415790)
ck('stored carrier completed its own task',L['complete'] and L['process_exit_code']==0 and L['systemd_run_client_exit']==0 and L['unit_stopped_observed'] and not L['unknown_lifecycle'] and C['complete'] and C['prefix_manifest_verified'] and C['committed'])
ck('collector binds six primaries',all(C['files'][name]['sha256']==inputs[R+'run_01/'+name]['sha256'] for name in ['quality_measures.json','head2_bias_changes.json','verification.json']))
ck('carrier binds collection bytes',L['carrier_files_before_receipt']['COLLECTION.json']['sha256']==inputs[R+'carrier/COLLECTION.json']['sha256'])
for rel,raw in originals.items():ck('input unchanged '+rel,(BASE/rel).read_bytes()==raw)
report={'schema':'hepta.fixed55.saved-preflight-actual-aggregate-crosscheck.v1','passed':True,'inputs':inputs,'checks':checks,'rows':rows,'residual_i16le_sha256':N['residual_i16le_sha256'],'PCM_norm_squared':sum(x*x for x in z),'all_110_actual_bias_words_match_preflight':True,'all_32_actual_train_means_match_preflight':True,'negative_fixed55_preflight_occurrences':19,'negative_context':'P06_02','actual_verification_minimum_matches_preflight':True,'actual_fresh_152_PCM_independently_read':False,'quality_target_rescored':False,'independent_external_normal_terminal_read':False,'reported_full_PCM_realization':V['method_invariants_passed'],'old64_19_count_not_used_as_evidence':True,'new_scientific_calls':0,'scope':'Preflight SSE/qualities and actual primary identities/means; no PCM/model/exp/log recomputation. Carrier receipt is saved evidence, not an independent normal-terminal observation.','wall_before_publication':time.monotonic()-started}
raw=(json.dumps(report,sort_keys=True,separators=(',',':'))+'\n').encode(); assert len(raw)<2<<20
with (OUT/'PREFLIGHT_ACTUAL_CROSSCHECK.json').open('xb') as f:f.write(raw)
print(json.dumps({'passed':True,'checks':len(checks),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'rows':rows},separators=(',',':')))
