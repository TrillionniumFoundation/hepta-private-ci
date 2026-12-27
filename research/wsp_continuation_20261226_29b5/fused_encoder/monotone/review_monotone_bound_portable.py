"""Independent stored-coefficient check of the TRAIN-only monotone candidate."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,hashlib,struct,time,os
cpu,wall=time.process_time(),time.monotonic()
base=Path(os.environ['HEPTA_MONOTONE_PROJECT_ROOT'])
p=Path(os.environ['HEPTA_E6_PARENT_CHECKPOINT'])
c=base/'selected_v1/E6_MONOTONE_CANDIDATE.private.json.gz'
b=base/'selected_v1/ROUNDOFF_BOUND.public.json'
s=base/'selected_v1/SELECTED.private.json'
def read(path):
 raw=path.read_bytes();return raw,{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
pr,pi=read(p);cr,ci=read(c);br,bi=read(b);sr,si=read(s)
parent=json.loads(gzip.decompress(pr));child=json.loads(gzip.decompress(cr));bound=json.loads(br);selected=json.loads(sr)
assert pi==bound['parent'] and ci==bound['candidate']==selected['candidate_checkpoint']
assert ci['sha256']=='bd4cd6cd73221444713459cd61950cb930b878ec69536d47769f7a12a1ba8189'
assert selected['selected_tick']==5
pn,cn=parent['network'],child['network']
other_parent=dict(parent);other_child=dict(child);other_parent.pop('network');other_child.pop('network');assert other_parent==other_child
assert set(pn)==set(cn)=={'w1','b1','w2','b2'}
for name in ('w1','b1'):assert pn[name]==cn[name]
assert pn['w2'][3]==cn['w2'][3] and pn['b2'][3]==cn['b2'][3]
u=F(1,2**53);absolute=F(1,2**1022);n=100;gamma=F(n)*u/(1-F(n)*u)
rows=[];changed=0
for i in range(3):
 old=list(map(F,pn['w2'][i]))+[F(pn['b2'][i])];new=list(map(F,cn['w2'][i]))+[F(cn['b2'][i])]
 assert len(old)==len(new)==49
 delta=[y-x for x,y in zip(old,new)];cube=delta[-1]+sum(map(abs,delta[:-1]),F())
 so=sum(map(abs,old),F());sn=sum(map(abs,new),F())
 e0=gamma*so+F(n)*absolute/(1-F(n)*u);e1=gamma*sn+F(n)*absolute/(1-F(n)*u)
 upper=cube+e0+e1;assert cube<=-F(1,2**24) and upper<0
 r=bound['rows'][i];assert r['row']==i and F(r['exact_affine_cube_upper'])==cube and F(r['rounded_score_difference_upper'])==upper
 changes=sum(struct.pack('<d',float(a))!=struct.pack('<d',float(z)) for a,z in zip(old,new));changed+=changes
 rows.append({'row':i,'changed_F64_words':changes,'exact_cube_upper':str(cube),'old_absolute_coefficient_sum':str(so),
 'new_absolute_coefficient_sum':str(sn),'summed_F64_error_upper':str(e0+e1),'summed_error_display':float(e0+e1),
 'rounded_difference_upper':str(upper),'rounded_difference_upper_display':float(upper)})
assert changed==9==bound['actual_changed_F64_words']
trainpath=base/'full_actor_train_v1/RESULT.private.json';tr,ti=read(trainpath);train=json.loads(tr)
out={'schema':'hepta.wsp.independent-monotone-stored-bound-review.v1','passed':True,'parent':pi,'candidate':ci,'input_bound':bi,'selection':si,'TRAIN_actual_result':ti,
'eligible_coordinates':147,'changed_F64_words':changed,'selected_tick':5,'rows':rows,
'unchanged_entire_nonnetwork_artifact':True,'unchanged_encoder_and_belief_row':True,
'numerical_contract':'For each finite common hidden vector in [-1,1]^48, a dot+bias formed from these products and sums, with at most 100 rounded operations per output satisfying binary64 relative error <=2^-53 plus absolute allowance <=2^-1022 and no overflow, has all three candidate continuation scores strictly smaller.',
'consequence':'If terminal scores, mask and deterministic exact tie rule are unchanged, a parent terminal action cannot become continuation; the same terminal winner remains.',
'not_proved':['arbitrary BLAS implementations satisfy the operation model','no continuation-to-continuation change','FOSD or mean/CVaR/J improvement on unseen worlds','quality on any new holdout'],
'new_model_calls':0,'new_PMF_calls':0,'new_worlds':0,'new_holdout_reads':0,'production_eligible':False,
'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
outpath=Path(os.environ['HEPTA_MONOTONE_REVIEW_OUTPUT'])
outpath.parent.mkdir(parents=True,exist_ok=True);outpath.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps({'passed':True,'changed_F64_words':changed,'max_error':max(r['summed_error_display'] for r in rows),'rows':rows,'CPU_seconds':out['CPU_seconds'],'output_sha256':hashlib.sha256(outpath.read_bytes()).hexdigest(),'train_keys':list(train)}))
