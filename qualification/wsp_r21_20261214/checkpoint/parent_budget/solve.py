"""Locked actual-parent trust region; old-data exploratory diagnostics only."""
import hashlib,importlib.util,io,json,math,os,sys,time
from fractions import Fraction as F
from pathlib import Path
os.environ.update(OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
import numpy as np
from scipy.linalg import svd
from profile_capture import ints,exact_norms
S=1<<149
LOCK_SHA='9a6f4cbbf374577e73db9dd58465d17bd93ba9b7f2d6deac5c705b2ad5cf29e1'
ORIGINAL_SHA='d6bcc8b7b3ac30553b6487899aac2131d03b3a3f9302fc6ac1e024800d35c928'
def sha(b):return hashlib.sha256(b).hexdigest()
def norm_upper(v):
 n=sum(x*x for x in v);r=math.isqrt(n);return F(r+(r*r<n),S)
def dn(exact):return {k:(int(v['denominator_scaled_2p298']),int(v['numerator_scaled_2p298'])) for k,v in exact.items()}
def profile_pass(exact):
 v=dn(exact);return all(40000*n<=d for d,n in v.values()) and 160000*sum(n for d,n in v.values())<=sum(d for d,n in v.values())
def report_norm(exact):
 v=dn(exact)
 return {'layers':{k:{'base_squared':float(F(d,S*S)),'delta_squared':float(F(n,S*S)),'relative_l2':math.sqrt(n/d)} for k,(d,n) in v.items()},'global_relative_l2':math.sqrt(sum(n for d,n in v.values())/sum(d for d,n in v.values())),'within_profile_exact_dyadic':profile_pass(exact)}

def pair_diagnostics(h,wp,base,bias,bscalar,source_z,part,y,out):
 start=time.monotonic();wi=list(ints(wp));bi=list(ints(base));W2=sum(v*v for v in wi)
 u=F(1,1<<24);eta=F(1,S);s=14*eta;P=norm_upper(wi);R=P/200;M=P+R
 E2=(u*M+s)/(1-u);T=norm_upper([a-b for a,b in zip(wi,bi)])+R+E2
 Q=(T+s)/(1-u);Emerge=u*Q+s+E2;gamma=772*u/(1-772*u)
 base_norm=norm_upper(bi);bb=abs(F(float(bscalar)));bias_abs=abs(F(float(bias)))
 under=4096*eta*(1+bb)/(1-772*u)
 tiny=np.float32(np.finfo(np.float32).tiny);small=np.asarray([1],dtype='<u4').view('<f4')[0]
 ftz_off=bool(np.float32(tiny*np.float32(.5))!=0);daz_off=bool(np.float32(small*np.float32(2)).view('<u4')==2)
 fmax=F((2**24-1)*2**104);all_safe=True
 records=[];lower=[];upper=[];real_stable=[];fp_stable=[];real_pair_counts=[];fp_pair_counts=[];maxE=F(0);max_inner=F(0)
 for row,zz in zip(h,source_z,strict=True):
  hi=[list(ints(x)) for x in row];hn=[norm_upper(x) for x in hi]
  errs=[v*Emerge+gamma*(v*(base_norm+Q)+bias_abs)+under for v in hn]
  maxE=max(maxE,*errs);inner=max(v*Q/bb for v in hn);max_inner=max(max_inner,inner)
  safe=max((1+gamma)*inner+4096*eta,(1+gamma)*(max(hn)*base_norm+bias_abs)+4096*eta,(1+gamma)*(max(hn)*(base_norm+Q)+bias_abs)+under)<fmax
  all_safe &= safe
  rs=np.zeros((7,7),dtype=np.int8);fs=rs.copy();lo=[];up=[]
  for j in range(7):
   for k in range(j+1,7):
    d=[a-b for a,b in zip(hi[j],hi[k])];a=sum(x*w for x,w in zip(d,wi));D2=sum(x*x for x in d)
    sign=1 if a>0 else -1 if a<0 else 0
    if sign and 40000*a*a>W2*D2:rs[j,k]=sign;rs[k,j]=-sign
    L=F(abs(a),S*S)-errs[j]-errs[k]
    if safe and ftz_off and daz_off and sign and L>0 and L*L>F(W2*D2,40000*S**4):fs[j,k]=sign;fs[k,j]=-sign
    center=float(F(a,S*S));r=math.sqrt(float(F(W2*D2,40000*S**4)));lo.append(center-r);up.append(center+r)
  win=int(zz.argmax());real_stable.append(all(rs[win,k]>0 for k in range(7) if k!=win));fp_stable.append(all(fs[win,k]>0 for k in range(7) if k!=win))
  real_pair_counts.append(int(np.count_nonzero(np.triu(rs,1))));fp_pair_counts.append(int(np.count_nonzero(np.triu(fs,1))))
  lower.append(lo);upper.append(up);records.append((win,rs,fs))
 real_stable=np.array(real_stable);fp_stable=np.array(fp_stable);summary={}
 for name,mask in [('all',np.ones(len(h),bool))]+[(p,part==p) for p in ('B','C','F')]:
  valid=mask&(y>=0);wrong=valid&(source_z.argmax(1)!=y)
  summary[name]={'inputs':int(mask.sum()),'labeled':int(valid.sum()),'real_linear_argmax_change_impossible':int(real_stable[mask].sum()),'real_linear_not_excluded':int((~real_stable[mask]).sum()),'fp32_argmax_change_impossible':int(fp_stable[mask].sum()),'fp32_not_excluded':int((~fp_stable[mask]).sum()),'currently_wrong_labeled':int(wrong.sum()),'wrong_labels_certified_unrepairable_by_this_slice_fp32':int((wrong&fp_stable).sum()),'all_class_pairs':int(21*mask.sum()),'real_robust_pair_orders':int(np.array(real_pair_counts)[mask].sum()),'fp32_robust_pair_orders':int(np.array(fp_pair_counts)[mask].sum())}
 buf=io.BytesIO();np.savez_compressed(buf,lower_display=np.array(lower),upper_display=np.array(upper),real_order=np.array([r[1] for r in records]),fp32_order=np.array([r[2] for r in records]),source_winner=source_z.argmax(1),real_stable=real_stable,fp32_stable=fp_stable)
 raw=buf.getvalue();(out/'private_pair_diagnostics.npz').write_bytes(raw)
 return {'summary':summary,'seconds':time.monotonic()-start,'pairs_per_input':21,'scope':'Fixed source H, parent-centered output ball; not upstream layers. FP32 statement conditional on ordinary IEEE CPU eight-lane arithmetic; not an unverified GPU runtime.','exact_real_sign_comparison':'40000*(d_int dot wp_int)^2 > ||d_int||^2*||wp_int||^2, with sign retained','exact_fp32_comparison':'abs(center)-Ej-Ek positive, rational square above radius squared times ||d|| squared','display_bounds_are_not_outward_rounded':True,'fp32_environment':{'gradual_underflow_probe_pass':ftz_off,'subnormal_input_probe_pass':daz_off,'all_candidate_dot_intermediate_overflow_bound_pass':bool(all_safe),'gamma_772':float(gamma),'Q_bound':float(Q),'merge_error_l2_bound':float(Emerge),'max_per_logit_error_bound':float(maxE),'max_inner_A_dot_absolute_bound':float(max_inner)},'private_artifact_sha256':sha(raw),'private_artifact_bytes':len(raw)}

def main(cfg):
 started=time.monotonic();out=Path(cfg['output']);assert sha((out/'LOCK.json').read_bytes())==LOCK_SHA
 orig=Path(cfg['original']);assert sha(orig.read_bytes())==ORIGINAL_SHA
 spec=importlib.util.spec_from_file_location('original_r18',orig);old=importlib.util.module_from_spec(spec);spec.loader.exec_module(old)
 capture=json.loads((out/'profile_capture.json').read_bytes());snapshot=(out/'profile_snapshot.npz').read_bytes();assert sha(snapshot)==capture['snapshot_sha256']
 with np.load(io.BytesIO(snapshot),allow_pickle=False) as a:q={k:a[k].copy() for k in a.files}
 exact=capture['exact_squared_norms'];norms=dn(exact);D=sum(d for d,n in norms.values());fixedN=sum(n for k,(d,n) in norms.items() if k!='scorer.3');Dout=norms['scorer.3'][0]
 fixed_pass=all(40000*n<=d for k,(d,n) in norms.items() if k!='scorer.3')
 global_num=F(D,160000)-fixedN;layer_num=F(Dout,40000)
 assert fixed_pass and global_num>=0,'NO_FEASIBLE_FIXED_SLICE_FAMILY'
 rsq=min(layer_num,global_num)/S**2;radius=math.sqrt(float(rsq));budget=radius*(1-1e-4)
 source,h,cached,labels,blocks=old.inputs(cfg);base,bias=old.read_base(cfg['base']);assert np.array_equal(base,q['base_output'].ravel())
 wp=q['parent_scorer_3'].ravel();olda=old.tensor(source,'model.scorer.3.A').ravel().astype(float);b=float(old.tensor(source,'model.scorer.3.B')[0,0]);assert abs(b)>1e-12
 ws64=base.astype(float)+b*olda;c=wp.astype(float)-ws64
 fixed=(old.lanes(h,base)+bias).astype('float32');forward=lambda a:(fixed+old.lanes(h,a)*np.float32(b)).reshape(935,7)
 original=forward(olda);parity=float(abs(original.astype(float)-cached).max());assert parity<5e-5
 y=labels['y'][:,0].astype(int);part=labels['part'];day=labels['day'];B=(part=='B')&(y>=0);assert B.sum()==200
 X=(h[B].astype(float)-h[B].astype(float).mean(1,keepdims=True)).reshape(-1,768)
 start=time.monotonic();U,s,Vt=svd(X,full_matrices=False,check_finite=True,lapack_driver='gesdd');svd_seconds=time.monotonic()-start
 rank=int((s>np.finfo(float).eps*max(X.shape)*s[0]).sum());U,s,Vt=U[:,:rank],s[:rank],Vt[:rank]
 n=int.from_bytes(source[:8],'little');header=json.loads(source[8:8+n]);offset=8+n+header['model.scorer.3.A']['data_offsets'][0]
 baseline={p:old.quality(original,y,part==p,day) for p in ('B','C','F')}
 counts=np.bincount(y[B],minlength=7);prior=np.log((counts+.5)/(counts.sum()+3.5));prior_z=np.tile(prior,(935,1))
 result={'schema':'hepta.wsp.actual-parent-budget-diagnostic.v1','lock_sha256':LOCK_SHA,'source_sha256':old.ADAPTER,'parent_sha256':capture['pins']['parent'],'base_sha256':old.BASE,'settlement_sha256':old.SETTLED,'blocks':blocks,'profile_capture_sha256':sha((out/'profile_capture.json').read_bytes()),'historical_B_C_F_already_open':True,'selection_performed':False,'production_eligible':False,'production_writes':0,'broker_calls':0,'cached_forward_max_abs':parity,'source_norm':capture['norm_report_source'],'budget':{'layer_radius':math.sqrt(float(layer_num/S**2)),'global_remaining_radius':math.sqrt(float(global_num/S**2)),'radius':radius,'solver_radius':budget,'active_constraint':'layer' if layer_num<=global_num else 'global','fixed_layers_within_profile':fixed_pass,'negative_global_remaining':False},'design_shape':list(X.shape),'design_rank':rank,'svd_seconds':svd_seconds,'baseline':baseline,'prior':{p:old.quality(prior_z,y,part==p,day) for p in ('B','C','F')},'candidates':[],'solver_comparisons':[]}
 private=[]
 def candidate(key,step,target,method,margin,seconds):
  a32=((wp.astype(float)+step-base.astype(float))/b).astype('<f4');assert np.isfinite(a32).all()
  image=bytearray(source);image[offset:offset+3072]=a32.tobytes();assert image[:offset]==source[:offset] and image[offset+3072:]==source[offset+3072:]
  filename=key+'.safetensors';path=out/filename
  with path.open('xb') as f:f.write(image)
  written=path.read_bytes();assert written==image;z=forward(old.tensor(written,'model.scorer.3.A').ravel())
  wc=np.asarray(base+np.float32(b)*a32,dtype='float32');ex=dict(exact);ex['scorer.3']=exact_norms(wp,wc)
  actual_u=wc.astype(float)-wp.astype(float);res=X@actual_u-target
  changed=np.flatnonzero(a32.view('<u4')!=olda.astype('<f4').view('<u4')).tolist()
  restore=bytearray(written);restore[offset:offset+3072]=source[offset:offset+3072];assert bytes(restore)==source
  r={'id':key,'method':method,'margin':margin,'filename':filename,'sha256':sha(written),'bytes':len(written),'changed_bit_words':len(changed),'changed_indices_A3':changed,'changed_numeric_words':int((a32.astype(float)!=olda).sum()),'allowed_tensor':'model.scorer.3.A','allowed_tensor_relative_indices':'[0,768)','all_other_bytes_exact':True,'inverse_restores_source_exact':True,'source_header_preserved_exact':True,'exact_squared_norms':ex,'norm':report_norm(ex),'actual_full_profile_pass':profile_pass(ex),'production_eligible':False,'optimization_seconds':seconds,'continuous_objective_mse':float(np.mean((X@step-target)**2)),'after_f32_merged_objective_mse':float(np.mean(res**2)),'after_f32_roundtrip_error_l2':float(np.linalg.norm(actual_u-step)),'effective_parent_distance':float(np.linalg.norm(actual_u)),'source_argmax_changes':int((z.argmax(1)!=original.argmax(1)).sum()),'quality':{p:old.quality(z,y,part==p,day) for p in ('B','C','F')}}
  private.append({**r,'actual_output_bits':wc.view('<u4').astype(object).tolist()});result['candidates'].append(r);return z
 for margin in (1,4):
  old_target=(margin*(np.eye(7)[y[B]]-1/7)-(original[B]-original[B].mean(1,keepdims=True))).ravel();target=old_target-X@c
  coef=s*(U.T@target);start=time.monotonic();solution=lambda lam:coef/(s*s+lam)
  if budget==0:lam=None;opt=np.zeros_like(coef)
  elif np.linalg.norm(solution(0))<=budget:lam=0.;opt=solution(0)
  else:
   lo=0.;hi=max(1.,float(s[0]**2))
   while np.linalg.norm(solution(hi))>budget:hi*=2
   for _ in range(90):
    mid=(lo+hi)/2
    if np.linalg.norm(solution(mid))>budget:lo=mid
    else:hi=mid
   lam=hi;opt=solution(lam)
  direct=Vt.T@opt;direct_seconds=time.monotonic()-start;dz=candidate(f'direct_m{margin}',direct,target,'SVD trust region',margin,direct_seconds)
  start=time.monotonic();v=np.zeros_like(coef);alpha=1.;momentum=v.copy();L=s[0]**2
  for _ in range(4096):
   nv=momentum-(s*s*momentum-coef)/L;nv*=min(1.,budget/max(float(np.linalg.norm(nv)),1e-300))
   na=(1+np.sqrt(1+4*alpha*alpha))/2;momentum=nv+(alpha-1)/na*(nv-v);v=nv;alpha=na
  step=Vt.T@v;grad_seconds=time.monotonic()-start;gz=candidate(f'apg4096_m{margin}',step,target,'4096 accelerated projected gradient',margin,grad_seconds)
  residual=X@direct-target;g=X.T@residual
  nominal_gap=None if lam is None else float(np.linalg.norm(g+lam*direct)*(radius+np.linalg.norm(direct))+.5*lam*max(0.,radius**2-float(direct@direct)))
  result['solver_comparisons'].append({'nominal_half_sse_gap_upper_estimate_f64':nominal_gap,'nominal_mse_gap_upper_estimate_f64':None if nominal_gap is None else 2*nominal_gap/len(target),'gap_estimate_is_not_outward_rounded':True,'inset_optimum_not_claimed_as_full_ball_optimum':True,'margin':margin,'lambda':lam,'direct_coordinate_norm':float(np.linalg.norm(opt)),'apg_coordinate_norm':float(np.linalg.norm(v)),'coordinate_distance':float(np.linalg.norm(v-opt)),'direct_kkt_residual':None if lam is None else float(np.linalg.norm(g+lam*direct)),'relative_kkt_residual':None if lam is None else float(np.linalg.norm(g+lam*direct)/max(1.,np.linalg.norm(X.T@target))),'max_raw_logit_difference':float(abs(dz.astype(float)-gz.astype(float)).max()),'argmax_differences':int((dz.argmax(1)!=gz.argmax(1)).sum())})
 result['margins']=pair_diagnostics(h,wp,base,bias,b,original,part,y,out)
 result.update(seconds=time.monotonic()-started,complete=True,numpy=np.__version__)
 assert sha(Path(cfg['adapter']).read_bytes())==old.ADAPTER
 with (out/'result.json').open('x') as f:json.dump(result,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')
 with (out/'verification_input.json').open('x') as f:json.dump({'candidates':private},f,allow_nan=False);f.write('\n')
 print(json.dumps({'phase':'solver','seconds':result['seconds'],'complete':True,'all_four_profile_pass':all(r['actual_full_profile_pass'] for r in result['candidates']),'margins':result['margins']['summary']}),flush=True)
if __name__=='__main__':main(json.loads(sys.argv[1]))
