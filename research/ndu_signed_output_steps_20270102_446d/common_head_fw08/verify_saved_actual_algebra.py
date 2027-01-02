from pathlib import Path
from fractions import Fraction as F
import json, hashlib, struct, datetime
p=Path('/tmp/chain446d-m02-common-direction-fw-v1')
raw=(p/'execution01/RESULT.json').read_bytes()
assert len(raw)==165381 and hashlib.sha256(raw).hexdigest()=='e53a07e2ed5da6182fb54660eb3f56348d6c606f0a44d7a58ba238b7f1d80283'
a=json.loads(raw)
def q(v): return F(int(v['numerator']),int(v['denominator']))
def wordq(v):
 x=float.fromhex(v['float_hex'])
 assert struct.pack('>d',x).hex()==v['word_hex']
 return F.from_float(x)
def enc(v):
 if isinstance(v,F):return {'numerator':str(v.numerator),'denominator':str(v.denominator)}
 if isinstance(v,dict):return {k:enc(x) for k,x in v.items()}
 if isinstance(v,list):return [enc(x) for x in v]
 return v
beta=F(3602879701896397,2**55);K=1+4*beta
assert q(a['certificates']['beta'])==beta
rows=a['actual_rows'];assert len(rows)==64
for i,r in enumerate(rows):
 C,A,Q=q(r['C']),q(r['A']),q(r['Q'])
 y0=-F(1,4)-C/2;y1=-F(1,4)-(C-2*A+Q)/2
 assert r['row']==i and 0<=C<=1 and 0<=Q<=1 and A*A<=C*Q
 assert y0==q(r['baseline_ideal_quality']) and y1==q(r['head_ideal_quality'])
 assert abs(wordq(r['baseline_quality'])-y0)==q(r['baseline_error'])
 assert abs(wordq(r['head_quality'])-y1)==q(r['direct_B_new_endpoint_error'])
groups=a['certificates']['groups']
assert [g['name'] for g in groups]==['george','jackson','lucas','nicolas']
assert sorted(i for g in groups for i in g['indices'])==list(range(64))
S=[sum((q(rows[i]['baseline_ideal_quality']) for i in g['indices']),F(0))/16 for g in groups]
mu=[(min(S)-4)/2,max(S)/2];theta=[4*beta/9,beta]
assert mu==[q(x) for x in a['certificates']['uniform_mu_box']]
assert theta==[q(x) for x in a['certificates']['theta_endpoints']]
records=[];all_corners=[]
for g in groups:
 ii=g['indices'];assert len(ii)==16
 A=sum((q(rows[i]['A']) for i in ii),F(0))/16
 B=sum((q(rows[i]['baseline_ideal_quality'])*q(rows[i]['A']) for i in ii),F(0))/16
 Q=sum((q(rows[i]['Q']) for i in ii),F(0))/16
 E=sum((q(rows[i]['baseline_error'])+q(rows[i]['direct_B_new_endpoint_error']) for i in ii),F(0))/16
 cs=[(1+th*u)*A/2-th*B/2 for th in theta for u in mu]
 gamma=min(cs);R=K*E/2;net=gamma-(1+8*beta)*Q/4-R
 assert A/2==q(g['d']) and B/2==q(g['h']) and Q/2==q(g['q'])
 assert gamma==q(g['direct_gamma']) and R==q(g['direct_B_both_endpoint_error'])
 assert net==q(g['direct_B_actual_F_lower']) and g['direct_B_positive']==(net>0)
 assert 2*A-Q==q(g['exact_MSE_decrease'])
 all_corners.extend(cs)
 general_corners=[(1+th*u)*A-th*B for th in theta for u in [F(-4),F(0)]]
 records.append({'source':g['name'],'A_mean':A,'B_mean':B,'Q_mean':Q,'E_both_mean':E,'half_mass_corners':cs,'half_mass_gain':net,'all_mass_per_speech_corners':general_corners,'all_mass_per_speech_gain':min(general_corners)-(1+8*beta)*Q/2-K*E})
assert all_corners==[q(x['gamma']) for x in a['certificates']['all_direct_corners']]
gamma=min(all_corners);qmax=max(x['Q_mean']/2 for x in records);Rmax=max(K*x['E_both_mean']/2 for x in records)
ideal=gamma-(1+8*beta)*qmax/2;net=ideal-Rmax
for k,v in {'gamma':gamma,'qmax':qmax,'ideal_B':ideal,'both_endpoint_Rmax':Rmax,'actual_F_lower':net}.items():assert v==q(a['certificates']['direct_B'][k])
assert net>0 and a['direct_B_positive']
general=min(x['all_mass_per_speech_gain'] for x in records)
assert general>0
baseline=wordq(a['native_mean_mse']['baseline']);head=wordq(a['native_mean_mse']['head'])
assert baseline-head==q(a['native_mean_mse']['word_decrease_exact'])
out={'schema':'chain446d.m02.fw.saved-actual-independent-algebra.v1','created_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'worker_result_identity':{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'reviewed_rows':64,'reviewed_sources':4,'reviewed_corners':16,'all_exact_relations_passed':True,'source_records':records,'half_mass_uniform_gain':net,'all_speech_masses_uniform_per_speech_gain':general,'cost_allowance_at_half_mass':net/K,'baseline_mse_word_exact':baseline,'head_mse_word_exact':head,'mean_mse_word_decrease_exact':baseline-head,'relative_mean_mse_word_improvement':(baseline-head)/baseline,'new_source_reads':0,'new_numeric_array_reads':0,'new_model_or_FW_executions':0,'all_m_claim':'For every m in [0,1], Delta F >= m*B_s for the same four empirical sources and any unchanged image law in [-4,0]. m=0 gives 0.','population_and_full_model_qualification':False}
outp=Path('/tmp/chain446d-m02-fw-actual-v1/INDEPENDENT_SAVED_ACTUAL_ALGEBRA_AND_ALL_MASS_EXTENSION_R1.json')
with outp.open('x') as f:f.write(json.dumps(enc(out),indent=2)+'\n')
print(json.dumps({'all_exact_relations_passed':True,'B_half':float(net),'B_per_speech_all_m':float(general),'half_mass_cost_allowance':float(net/K),'baseline_mse':float(baseline),'head_mse':float(head),'mean_mse_decrease':float(baseline-head),'relative_mse_improvement':float((baseline-head)/baseline),'new_scientific_executions':0,'path':str(outp),'bytes':outp.stat().st_size,'sha256':hashlib.sha256(outp.read_bytes()).hexdigest()}))
