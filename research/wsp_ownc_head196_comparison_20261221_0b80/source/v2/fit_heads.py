"""Fit seven fixed final-layer candidates from development177 only."""
import copy,traceback
from export_head196 import export as export_head_bytes
from qp_block_export import export as export_qp_blocks
from head_common import *
def main(root):
 root=Path(root).resolve();started,cpu=time.monotonic(),time.process_time()
 manifest=json_read(root/'INPUT_MANIFEST.json');profile=numerical_profile(root)
 out=Writer(root/'fit',cap=PHASE_CAPS['fit']['output_bytes']);out.json('NUMERICAL_PROFILE_BEFORE.json',profile)
 extra=list(profile['loaded_files'])
 events,opened=scoped_opens(root,manifest,'fit',out,extra)
 result=dict(completed=False,full_Actor_calls=0,new_worlds=0,fit_worlds=0,counts={})
 try:
  for name,identity in manifest['fit_inputs'].items():read(root/name,identity)
  model,network,interfaces=load_network(root);mm=interfaces.Gram_mm
  out.json('SOURCE_AST_IDENTITY.json',interfaces.source_identity)
  theta0=np.column_stack((network['w2'],network['b2']));need(theta0.shape==(4,49),'theta0')
  rho2=rho_squared(theta0);need(rho2>0,'positive original three-head budget')
  rho=math.sqrt(float(rho2));G=np.zeros((4,49,49));g=np.zeros((4,49));constants=np.zeros(4);head_weights=np.zeros(4)
  out.save('THETA0.f64le',words(theta0))
  parent_pin=pin(read(root/'inputs/e6.json.gz'))
  artifact,mapping=export_head_bytes(words(theta0),parent_pin['sha256'])
  parent_head=out.save('PARENT_HEAD196.safetensors',artifact)
  parent_mapping=out.json('PARENT_HEAD196_MAPPING.json',mapping)
  for case in manifest['cases']:
   if not case['fit']:continue
   world,fwd,h,base=reconstruct(root,case,network,interfaces,result['counts']);teacher_start=time.process_time();target,valid=teacher(root,case,world)
   result['counts']['teacher_target_cpu_seconds']=result['counts'].get('teacher_target_cpu_seconds',0.)+time.process_time()-teacher_start
   phi=np.column_stack((h,np.ones(case['states'])));residual=target-base
   prefix=case['output_name']+'/'
   out.save(prefix+'H48.f64le.gz',gzip.compress(words(h),mtime=0))
   out.save(prefix+'OUT0_4.f64le.gz',gzip.compress(words(base),mtime=0))
   out.save(prefix+'TARGET4.f64le.gz',gzip.compress(words(target),mtime=0))
   out.save(prefix+'RESIDUAL4.f64le.gz',gzip.compress(words(residual),mtime=0))
   out.json(prefix+'FIT_WEIGHTS.json',dict(legal_rows=[int(valid[:,j].sum()) for j in range(4)],weights=[(1.0/(4*177*int(valid[:,j].sum())) if valid[:,j].any() else 0.) for j in range(4)]))
   gram_start=time.process_time()
   for j in range(4):
    selected=np.flatnonzero(valid[:,j]);n=len(selected)
    if not n:continue
    weight=1.0/(4*177*n);ph=phi[selected];rr=residual[selected,j]
    G[j]+=mm(ph.T,ph*weight);g[j]+=mm(ph.T,rr*weight)
    constants[j]+=0.5*float(np.sum((rr*rr)*weight));head_weights[j]+=weight*n
   result['counts']['Gram_cpu_seconds']=result['counts'].get('Gram_cpu_seconds',0.)+time.process_time()-gram_start
   result['fit_worlds']+=1
   if result['fit_worlds']%25==0:print(json.dumps(dict(phase='fit-hidden',worlds=result['fit_worlds'])),flush=True)
  need(result['fit_worlds']==177,'development count')
  need(result['counts']['hidden_rows']==76984,'predeclared development hidden rows')
  out.save('GRAM_BEFORE_SYMMETRIZATION.f64le',words(G))
  G=(G+np.swapaxes(G,1,2))*0.5
  regularization=0.001;A=G+regularization*np.eye(49)[None,:,:]
  eigen_start=time.process_time();eig,vec=np.linalg.eigh(A);need(np.isfinite(eig).all() and float(eig.min())>0,'SPD stored Gram')
  result['counts']['shared_eigendecomposition_cpu_seconds']=time.process_time()-eigen_start
  need(np.isfinite(g).all(),'finite normal equation RHS')
  const=float(np.sum(constants));projected=np.einsum('hji,hj->hi',vec,g,optimize=False)
  out.save('GRAM.f64le',words(G));out.save('A.f64le',words(A));out.save('G_RHS.f64le',words(g))
  out.save('EIGENVALUES.f64le',words(eig));out.save('EIGENVECTORS.f64le',words(vec));out.save('CONSTANTS.f64le',words(constants))
  block_layout=export_qp_blocks(out,words(A),words(g),words(G),words(np.asarray([const],dtype=np.float64)),str(rho2))
  reports={};candidates={};rounding={}
  def solve(mu,active):
   coeff=projected/(eig+mu);coeff[~np.asarray(active)]=0.
   return np.einsum('hij,hj->hi',vec,coeff,optimize=False)
  def save_candidate(name,delta,active,solver):
   serialization_cpu=time.process_time()
   actual,raw,history=seal_theta(theta0,delta,rho2,active)
   need(all(words(actual[j])==words(theta0[j]) for j in range(4) if not active[j]),'inactive head exact bytes')
   effective=actual-theta0
   param=out.save(name+'/THETA.f64le',raw)
   artifact=copy.deepcopy(model);artifact['network']['w2']=actual[:,:48].tolist();artifact['network']['b2']=actual[:,48].tolist()
   fixed0=copy.deepcopy(model);fixed1=copy.deepcopy(artifact)
   for x in (fixed0,fixed1):
    del x['network']['w2'];del x['network']['b2']
   need(jb(fixed0)==jb(fixed1),'only fixed final head may change')
   modelpin=out.json(name+'/MODEL.json.gz',artifact)
   reopened=json_read(out.root/modelpin['name'])
   need(words(np.asarray(reopened['network']['w2'],dtype=np.float64))==words(actual[:,:48]) and
    words(np.asarray(reopened['network']['b2'],dtype=np.float64))==words(actual[:,48]),'deployed JSON head roundtrips exact theta words')
   head_raw,head_mapping=export_head_bytes(raw,parent_pin['sha256'])
   headpin=out.save(name+'/HEAD196.safetensors',head_raw)
   mappingpin=out.json(name+'/HEAD196_MAPPING.json',head_mapping)
   candidates[name]=dict(parameters=param,model=modelpin,head_safetensors=headpin,head_byte_mapping=mappingpin,active_heads=list(map(bool,active)))
   rounding[name]=history
   grad=np.einsum('hij,hj->hi',A,effective,optimize=False)-g
   reports[name]=dict(solver=solver,objective_before_serialization=objective(delta,A,g,const),
    objective_after_serialization=objective(effective,A,g,const),
    serialized_exact_norm_squared=history[-1]['norm_squared_exact'],rho_squared_exact=str(rho2),
    fixed_shrinkages=len(history)-1,active_gradient_norm=float(np.linalg.norm(grad[np.asarray(active)])),
    effective_delta_max_rounding_difference=float(np.max(np.abs(effective-delta))),deployed_model_head_word_roundtrip=True)
   out.save(name+'/EFFECTIVE_DELTA.f64le',words(effective))
   reports[name]['serialization_and_report_cpu_seconds']=time.process_time()-serialization_cpu
  for name,active in [('direct_q147',[True,True,True,False]),('direct_belief49',[False,False,False,True]),('direct_joint196',[True]*4)]:
   s=time.process_time();d=solve(0.,active);unconstrained=float(np.linalg.norm(d));lo=hi=0.;bracket=[];bisect_trace=[]
   if unconstrained>rho:
    hi=max(1.,float(np.linalg.norm(g[np.asarray(active)]))/rho)
    for k in range(60):
     norm=float(np.linalg.norm(solve(hi,active)));bracket.append(dict(mu=hi,norm=norm))
     if norm<=rho:break
     hi*=2.;need(math.isfinite(hi),'KKT bracket overflow')
    else:raise ArithmeticError('KKT bracket exhausted')
    for _ in range(100):
     mid=(lo+hi)*.5;norm=float(np.linalg.norm(solve(mid,active)))
     bisect_trace.append(dict(lo=lo,hi=hi,mid=mid,norm=norm))
     if norm>rho:lo=mid
     else:hi=mid
    d=solve(hi,active)
   stationarity=np.einsum('hij,hj->hi',A,d,optimize=False)+hi*d-g
   resid=float(np.linalg.norm(stationarity[np.asarray(active)]))
   need(resid<=1e-10*(1+float(np.linalg.norm(g[np.asarray(active)]))),'numerical KKT stationarity')
   need(float(np.linalg.norm(d))<=rho*(1+1e-13),'numerical KKT primal')
   solver=dict(method='shared-mu ball KKT eigenbasis',mu=hi,bisections=100 if unconstrained>rho else 0,
    bracket=bracket,bisection_trajectory=bisect_trace,unconstrained_norm=unconstrained,solution_norm=float(np.linalg.norm(d)),
    stationarity_residual=resid,complementarity_residual=hi*abs(float(np.sum(d*d))-float(rho2)),cpu_seconds=time.process_time()-s,
    radial_projection_of_unconstrained_solution=False)
   save_candidate(name,d,active,solver)
  d=np.zeros((4,49));L=float(eig.max());step=1./L;trajectory=[];trace_parameters=[];pgd_cpu=time.process_time();update_cpu=0.
  for iteration in range(2001):
   value=objective(d,A,g,const)
   if trajectory:need(value<=trajectory[-1]['objective']+1e-11*(1+abs(trajectory[-1]['objective'])),'fixed-step PGD monotonicity tolerance')
   trajectory.append(dict(iteration=iteration,objective=value,norm=float(np.linalg.norm(d))))
   trace_parameters.append(d.copy())
   if iteration in (20,100,500,2000):
    save_candidate('pgd'+str(iteration),d,[True]*4,dict(method='same-Gram full-batch projected gradient',iteration=iteration,
     step_size=step,L=L,cumulative_cpu_seconds_including_previous_checkpoints=time.process_time()-pgd_cpu,
     gradient_projection_cpu_seconds=update_cpu,full_network_backprop=False,Torch_calls=0))
   if iteration==2000:break
   update_start=time.process_time();grad=np.einsum('hij,hj->hi',A,d,optimize=False)-g;d=d-step*grad
   norm=float(np.linalg.norm(d))
   if norm>rho:d=d*(rho/norm)
   need(np.isfinite(d).all(),'PGD finite')
   update_cpu+=time.process_time()-update_start
  need(all(reports['direct_joint196']['objective_after_serialization']<=reports['pgd'+str(i)]['objective_after_serialization']+1e-10*(1+abs(const)) for i in (20,100,500,2000)),'direct numerical optimum versus same-objective PGD')
  out.json('PGD_TRAJECTORY.json',trajectory);out.save('PGD_TRAJECTORY_PARAMETERS.f64le.gz',gzip.compress(words(np.asarray(trace_parameters)),mtime=0))
  out.json('SERIALIZATION_NORM_CHECKS.json',rounding);out.json('SOLVER_REPORTS.json',reports)
  audit_names=('THETA0.f64le','GRAM_BEFORE_SYMMETRIZATION.f64le','GRAM.f64le','A.f64le','G_RHS.f64le','CONSTANTS.f64le','SOLVER_REPORTS.json','SERIALIZATION_NORM_CHECKS.json')
  out.json('EXACT_QP_AUDIT_INPUTS.json',dict(schema='hepta.own-c-head196.stored-QP-audit-inputs.v1',
   artifacts={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in out.manifest if x['name'] in audit_names},
   candidates=candidates,rho_squared_exact=str(rho2),mu={a:reports[a]['solver'].get('mu') for a in ARMS},block_layout=block_layout,
   scope='stored binary64 A/g and actual serialized parameter words; separate exact audit, no model or fitting rerun'))
  seal=dict(schema='hepta.own-c-head196.seven-sealed.v2',candidates=candidates,parent=parent_pin,
   source_protocol_sha256=pin(read(root/'PROTOCOL.json'))['sha256'],parent_head_safetensors=parent_head,parent_head_byte_mapping=parent_mapping,
   rho_squared_exact=str(rho2),rho_float=rho,lambda_value=regularization,lambda_hex=regularization.hex(),baseline_objective=const,
   head_weight_sums=head_weights.tolist(),residual_center='original AST W2 @ h plus separate bias exact saved out0; never phi49 theta0',
   shared_Gram_and_RHS=True,fit_worlds=177,audit_worlds_used_for_fitting=0,
   external_truth_or_evaluation_payload_read=False,full_Actor_calls=0,parameters_each=196)
  after=numerical_profile(root);need(after==profile,'numeric profile unchanged through fit');out.json('NUMERICAL_PROFILE_AFTER.json',after)
  need(set(candidates)==set(ARMS),'seven fixed candidates')
  out.json('SEALED_PARAMETERS.json',seal)
  result.update(completed=True,candidates=ARMS,solver_reports=reports,arithmetic_audit=interfaces.arithmetic_audit)
 except BaseException as e:result['error']=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
 audit_events=len(events);audit_file=out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),read_files=sorted(opened),scope='snapshot before final metadata writes; Python opens only'))
 result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
   python_open_audit=audit_file,python_open_event_count=audit_events,output_bytes_before_result=out.bytes)
 out.json('RESULT.json',result);out.finish();print(json.dumps({k:result[k] for k in ('completed','fit_worlds','cpu_seconds','wall_seconds')}),flush=True)
 return 0 if result['completed'] else 1
if __name__=='__main__':
 sys.set_int_max_str_digits(50000);raise SystemExit(main(sys.argv[1]))

