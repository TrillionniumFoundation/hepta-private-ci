"""Independent checks of frozen arithmetic, complete saved archive and value bounds."""
from pathlib import Path
from fractions import Fraction as F
import gzip, hashlib, io, json, struct, tarfile

B=Path(__file__).resolve().parents[1]; O=Path(__file__).resolve().parent
P=B/'repo_audit_logmass_actual_application_v1'; A=P/'first_application_v2'
checks=0
def check(x,label):
 global checks
 if not x:raise ValueError(label)
 checks+=1
def read(p):return json.loads(p.read_bytes())
def pin(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def rat(v):return F(int(v['numerator']),int(v['denominator']))
def word(v):
 raw=bytes.fromhex(v.get('ieee754_le_hex',v.get('raw_le_hex')))
 x=struct.unpack('<d',raw)[0];check(x.hex()==v['f64_hex'],'F64 word identity');return F.from_float(x)
def expbounds(w):
 if w['f64_hex']=='-inf':return F(0),F(0)
 x=word(w);check(abs(x)<=16,'fixed exponent range')
 if not x:return F(1),F(1)
 a=abs(x);t=F(1);s=t
 for k in range(1,97):t*=a/k;s+=t
 lo,hi=s,s+t*a/97/(1-a/98)
 if x<0:lo,hi=1/hi,1/lo
 d=1<<200
 return F(lo.numerator*d//lo.denominator,d),F(-((-hi.numerator*d)//hi.denominator),d)

ready=read(P/'READY_V2.json')
for key in ['handoff','publication_index','result','result_zh','source','transport']:
 ref=ready[key];check(pin(Path(ref['path']).read_bytes())=={k:ref[k] for k in ('bytes','sha256')},'ready '+key)
idx=read(P/'PUBLICATION_INDEX_V2.json')['all_members']
expected=dict(idx,**{'PUBLICATION_INDEX_V2.json':pin((P/'PUBLICATION_INDEX_V2.json').read_bytes())})
raw=(P/'COMPLETE_APPLICATION_V2.tar.gz').read_bytes()
check(pin(raw)=={'bytes':214974,'sha256':'e74470f77c61715388a3654c8fa96952d5d595dc0db03ee2733401cc7a8afa64'},'whole compressed archive')
expanded=gzip.decompress(raw)
with tarfile.open(fileobj=io.BytesIO(expanded),mode='r:') as z:
 members=z.getmembers();check(len(members)==len({x.name for x in members})==164,'unique complete members')
 check(set(x.name for x in members)==set(expected),'exact complete archive inventory')
 for m in members:
  check(m.isfile() and not m.issym() and not m.islnk(),'regular archive member')
  b=z.extractfile(m).read();check(pin(b)==expected[m.name] and b==(P/m.name).read_bytes(),'complete original '+m.name)
binding=read(P/'source_v2/INPUT_BINDING.json')
for name,r in binding['inputs'].items():check(pin(Path(r['path']).read_bytes())=={k:r[k] for k in ('bytes','sha256')},'source original '+name)
check(read(A/'INPUT_BEFORE.json')==read(A/'INPUT_AFTER.json'),'all original inputs unchanged')
check(read(A/'SOURCE_BEFORE.json')==read(A/'SOURCE_AFTER.json')==read(P/'source_v2/SOURCE_MANIFEST.json')['files'],'frozen application source')
result=read(A/'RESULT.json');process=read(A/'PROCESS.json');rows=read(A/'CHECKS.json')
check(result['passed'] and process['passed'] and process['error'] is None and not process['finalization_errors'],'application actual success')
check(len(rows)==1197 and all(r['passed'] is True for r in rows),'complete application checks')
check(not read(P/'first_application_v1/PROCESS.json')['passed'],'original V1 failure retained')
check(result['original_G_status']=='FAILED' and not result['full_IEEE_graph_error_bound'] and not result['new_holdout_or_population_claim'],'scope distinctions')

policies=read(A/'POLICY_MASS_INTERVALS.json')['complete_prefix'];check(len(policies)==44,'all original policy rows')
hs=[];roots={}
for r in policies:
 bounds=[expbounds(w) for w in r['original_words']]
 check(bounds==[(rat(x['lower']),rat(x['upper'])) for x in r['exp_intervals']],'independent Taylor directed interval')
 lo=sum((x[0] for x in bounds),F());hi=sum((x[1] for x in bounds),F());eps=max(abs(lo-1),abs(hi-1))
 check(0<lo<=hi and eps<1,'positive action mass')
 h=eps/(1-eps)/4;hs.append(h)
 check(rat(r['h'])==h and rat(r['log_mass_abs_upper'])==4*h,'raw mass displacement bound')
 if r['tree_kind']=='dynamic_tree' and not r['path']:roots[r['row']]=(bounds,hi,h)
h=max(hs);check(h==rat(result['max_h']) and h<F(27,10**18),'actual small mass bound')
laws=read(A/'C0_LAW_BINDINGS.json')['complete_prefix'];check(len(laws)==20,'all C0 positions')
diffs=[];margins=[];handles=set()
for r in laws:
 w=r['original_common_words'];p,q=word(w['probability_plus']),word(w['complement'])
 xm,xp=map(word,w['increments']['tuple']);rho,kappa,amp=map(word,w['coefficients']['tuple'])
 check(p>0 and q>0 and xp>xm,'positive event law')
 pn,qn=p/(p+q),q/(p+q);dx=xp-xm;cov=pn*qn*dx*dx
 margin=min(pn,qn)*dx*dx-2*amp*F(27,20);margins.append(margin)
 check(margin==rat(r['M2_margin'])>0,'strict complete-box M2')
 check(cov==rat(r['exact_covariance']) and pn==rat(r['exact_normalized_plus']) and qn==rat(r['exact_normalized_minus']),'exact raw normalization')
 check(F(1,20)<=rho<=F(1,8) and F(1,50)<=kappa<=F(1,16) and F(1,10)<=amp<=F(1,4),'retained parameter range')
 check(-(1+rho)-kappa<F(-7,20)-amp and (1+rho)+kappa>1 and 1+rho+3*kappa<=F(21,16),'root enclosure and derivative')
 for mode,s in r['original_native_steps'].items():
  a,b=bytes.fromhex(s['original_request_line_hex']),bytes.fromhex(s['original_return_line_hex'])
  check(a.endswith(b'\n') and b.endswith(b'\n') and a.count(b'\n')==b.count(b'\n')==1,'native framing')
  check(hashlib.sha256(a[:-1]).hexdigest()==s['original_request_sha256'] and hashlib.sha256(b).hexdigest()==s['original_return_sha256'],'original request and return digest domains')
  request=a[:-1].decode().split('\t');answer=b[:-1].decode().split('\t')
  handle=request[1];check(handle not in handles and answer[:4]==['OK',handle,'LINEARIZE',s['original_request_sha256']],'unique original native return');handles.add(handle)
  nr=list(map(word,s['original_normalized_return_words']['tuple']));dd=[nr[0]-qn,nr[1]-pn];diffs+=dd
  check(dd==list(map(rat,s['actual_return_minus_exact_raw_normalization'])),'normalization difference retained')
check(len(handles)==40 and len(diffs)==80 and sum(d!=0 for d in diffs)==8 and max(map(abs,diffs))==F(1,2**54),'actual normalization discrepancy')
fee=read(A/'ACTUAL_FEE_AND_ETA_WORDS.json');ce=rat(fee['emit_fee_exact_word']);cr=rat(fee['refine_fee_exact_word'])
lower=min(-ce,-F(1,3)-cr)+F(7,20)-h;upper=1-max(1-ce,F(20,21)-cr)-h
check(lower==rat(result['common_box']['lower_margin_after_logmass'])>0 and upper==rat(result['common_box']['upper_margin_after_logmass'])>0,'actual raw-mass invariant box')
gains=read(A/'TERMINAL_GAIN_WORDS.json')['complete_prefix'];check(len(gains)==42,'all terminal gain pairs')
minimum=min(rat(x['new_gross_word_exact'])-rat(x['base_gross_word_exact']) for x in gains)
check(minimum==rat(result['gain']['minimum_saved_word_terminal_gain'])>F(1,5),'strict minimum gross gain')
check(minimum*F(16,21)**2==rat(result['gain']['saved_word_real_root_gain_non_strict_lower'])>F(256,2205),'depth-two positive real gain')
ceiling=F(21,20)*F(15,16)+F(1,50)*F(15,16)**3
check(ceiling==F(8199,8192)>1-ce+h,'strict continuation upper bound')
stops=read(A/'STRICT_STATIC_ADVANTAGE.json')['complete_prefix'];check(len(stops)==2,'both Stop comparisons')
bounds=[]
for r in stops:
 es,mass,hh=roots[r['row']];sc=(es[1][0]+es[2][0])/mass
 d=rat(r['dynamic_combined_root_fee'])-rat(r['static_combined_root_fee']);g=word(r['gross_original_word']);gap=g-ce-(F(15,16)-cr)
 check(sc==rat(r['s_C_lower']) and gap==rat(r['g_minus_cE_minus_R_star'])>0 and d==rat(r['d_actual_combined_word_difference'])>0,'saved Stop premises')
 bound=d+sc*gap-hh;bounds.append(bound)
 check(bound==rat(r['static_minus_dynamic_lower'])>0,'strict static advantage with actual fees')
check(min(bounds)==rat(result['global_static_minus_dynamic_real_lower']),'same-context minimum lower bound')
out={'schema':'ndu.root-raw-mass-application-review.v1','passed':True,'checks':checks,'complete_archive_members':164,
 'original_policy_rows':44,'original_native_returns':40,'original_normalization_words':80,'different_normalization_words':8,
 'whole_archive':pin(raw),'application_result':pin((A/'RESULT.json').read_bytes()),'source_application_not_reexecuted':True,
 'new_model_native_codec_target_calls':0,'independent_exact_arithmetic_recomputed':True,
 'strict_real_root_gain_exceeds_256_over_2205':True,'same_owner_static_advantage_positive':True,
 'IEEE_full_execution_graph_bound':False,'new_holdout_or_population_claim':False,'prior_V1_and_G_failures_preserved':True}
with (O/'ROOT_REVIEW.json').open('x') as f:f.write(json.dumps(out,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,ensure_ascii=False))
