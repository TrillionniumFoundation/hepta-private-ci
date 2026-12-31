from pathlib import Path
from fractions import Fraction as F
import zipfile,hashlib,json,gzip,io,struct,ast
p=Path('/home/qian-qi/work/wsp-positive-belief-residual-bd719729-20261231/inputs')
def readz(name,member):
 with zipfile.ZipFile(p/name) as z:return z.read(member)
def arr(raw,key):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:b=z.read(key+'.npy')
 if b[6:8]==b'\x01\x00':n=struct.unpack('<H',b[8:10])[0];o=10
 else:n=struct.unpack('<I',b[8:12])[0];o=12
 h=ast.literal_eval(b[o:o+n].decode('latin1'));assert not h['fortran_order']
 shape=h['shape'];assert len(shape)==2
 code={'<f4':'f','<f8':'d'}[h['descr']]
 v=struct.unpack('<'+str(shape[0]*shape[1])+code,b[o+n:])
 return [list(v[i*shape[1]:(i+1)*shape[1]]) for i in range(shape[0])]
trainraw=readz('TASK_EDIT_RESULTS.zip','results/TRAIN_EPISODES.jsonl.gz')
assert hashlib.sha256(trainraw).hexdigest()=='4f06e81ffe4c62de086f221de7f798c85d52a02d20a2042b98f2abbcb98cb9ea'
rows=[json.loads(l) for l in gzip.decompress(trainraw).splitlines()]
oldraw=readz('REACHABILITY_V1.zip','results/RESULTS.json');assert hashlib.sha256(oldraw).hexdigest()=='9298b6233fffa46069e07d7472144e0fb31ed06711acde3805318e3cd9a8fcc4'
old=json.loads(oldraw)
fitraw=readz('POSTERIOR_REACHABILITY_V1.zip','results/science/RESULTS.json');assert hashlib.sha256(fitraw).hexdigest()=='2294fa3cbd23cae51cb60d1e656257a19daff9b738d0ab6b1902273482501718'
fit=json.loads(fitraw)
qraw=readz('POSTERIOR_REACHABILITY_V1.zip','results/science/POSTERIOR.npz');assert hashlib.sha256(qraw).hexdigest()=='de08b356a69275fcdfd826074d8443a94271e984e71dc70033dd1d88c8be945e'
q=arr(qraw,'joint');base=readz('TASK_EDIT_RESULTS.zip','results/FIELDS.npz')
unit=F(1,2**53);gam=99*unit/(1-99*unit);tiny=F(196,2**1074)
report={'schema':'hepta.positive-residual.independent-row-witness.v1','scope':'Exact stored TRAIN arithmetic only; no solver, model, generator or filter calls.','input_sha256':{n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in ('TASK_EDIT_RESULTS.zip','POSTERIOR_REACHABILITY_V1.zip','REACHABILITY_V1.zip')},'models':{}}
for name in ('hcsn','ewma'):
 plan=old['probes'][name];w=arr(base,name+'_prior');sc=fit['probes'][name]['rms'][24:]
 assert len(sc)==24 and len(plan['constraint_row_indices'])==354
 c=[F(sc[2*j])+F(sc[2*j+1]) for j in range(12)];assert min(c)>0
 wt=[F(w[1][j])-F(w[0][j]) for j in range(24)]
 hits=[];guard_hits=[]
 for k,(i,s,mu) in enumerate(zip(plan['constraint_row_indices'],plan['constraint_signs'],plan['required_margins'])):
  x=[F(v) for v in rows[i]['features'][name]];qr=[F(v) for v in q[i]]
  b=int(s)*sum(a*z for a,z in zip(x,wt));r=F(mu)-b
  m=[int(s)*(qr[2*j]-qr[2*j+1]) for j in range(12)]
  kap=max([F(0)]+[a/z for a,z in zip(m,c)]);gap=r-4*kap
  K=sum(abs(x[j]*F(w[t][j])) for j in range(24) for t in (0,1))
  mt=[m[j]-gam*(qr[2*j]+qr[2*j+1]) for j in range(12)];rt=r+gam*K+tiny
  gkap=max([F(0)]+[a/z for a,z in zip(mt,c)]);ggap=rt-4*gkap
  row=dict(constraint_index=k,train_row_index=i,row_id=rows[i]['row_id'],seed=rows[i]['seed'],mirror=rows[i]['mirror'],kind=rows[i]['kind'],required_sign=int(s),mu_exact=str(F(mu)),signed_parent_exact=str(b),residual_required_exact=str(r),max_budget_slope_exact=str(kap),budget_upper_exact=str(4*kap),strict_gap_exact=str(gap),strict_gap_float=float(gap),all_signed_q_differences_nonpositive=all(v<=0 for v in m))
  if gap>0:
   row.update(M_exact=[str(v) for v in m],c_exact=[str(v) for v in c],input_q_hex=[v.hex() for v in q[i]],input_old_features_hex=[v.hex() for v in rows[i]['features'][name]],input_old_rows_hex=[[v.hex() for v in a] for a in w],input_rms_q_hex=[v.hex() for v in sc],input_mu_hex=float(mu).hex())
   hits.append(row)
  if ggap>0:guard_hits.append({'constraint_index':k,'train_row_index':i,'strict_gap_exact':str(ggap)})
 report['models'][name]={'named_constraints':354,'simple_unbuffered_row_witnesses':len(hits),'gamma_guard_row_witnesses':len(guard_hits),'exact_unbuffered_budget_infeasible':bool(hits),'strongest_witness':max(hits,key=lambda v:F(v['strict_gap_exact'])) if hits else None,'all_witness_row_indices':[v['train_row_index'] for v in hits]}
out=Path('/home/qian-qi/work/wsp-positive-belief-residual-bd719729-20261231/INDEPENDENT_ROW_WITNESS.json');out.parent.mkdir(parents=True,exist_ok=True)
raw=(json.dumps(report,indent=2,allow_nan=False)+'\n').encode();out.write_bytes(raw)
print(json.dumps({'path':str(out),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'models':{k:{z:v[z] for z in ('named_constraints','simple_unbuffered_row_witnesses','gamma_guard_row_witnesses','exact_unbuffered_budget_infeasible','all_witness_row_indices')} for k,v in report['models'].items()},'witness_summary':{k:{z:v['strongest_witness'][z] for z in ('constraint_index','train_row_index','row_id','seed','mirror','mu_exact','signed_parent_exact','residual_required_exact','max_budget_slope_exact','strict_gap_float','all_signed_q_differences_nonpositive')} if v['strongest_witness'] else None for k,v in report['models'].items()}}))