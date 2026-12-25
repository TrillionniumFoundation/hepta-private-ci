"""Apply sealed 196-word heads to cached E6 state features, then save actions."""
import traceback
from head_common import *
def main(root):
 root=Path(root).resolve();started,cpu=time.monotonic(),time.process_time()
 manifest=json_read(root/'INPUT_MANIFEST.json');profile=numerical_profile(root)
 fit=root/'fit';fit_manifest=json_read(fit/'OUTPUT_MANIFEST.json')
 need(json_read(fit/'RESULT.json')['completed'],'fit completed before any audit labels')
 for x in fit_manifest:read(fit/x['name'],{k:x[k] for k in ('bytes','sha256')})
 seal=json_read(fit/'SEALED_PARAMETERS.json');need(set(seal['candidates'])==set(ARMS),'all seven parameters sealed')
 out=Writer(root/'applied',cap=PHASE_CAPS['applied']['output_bytes'])
 extra=[fit/x['name'] for x in fit_manifest]+[fit/'OUTPUT_MANIFEST.json']+list(profile['loaded_files'])
 events,opened=scoped_opens(root,manifest,'apply',out,extra)
 result=dict(completed=False,full_Actor_calls=0,gradient_steps=0,worlds=0,counts={},parameters_sealed_before_audit=True)
 try:
  for name,identity in manifest['apply_inputs'].items():read(root/name,identity)
  model,net,interfaces=load_network(root);mm=interfaces.Gram_mm
  out.json('SOURCE_AST_IDENTITY.json',interfaces.source_identity)
  theta0=array(read(fit/'THETA0.f64le'),(4,49));params={};deltas={};deployment={}
  for arm in ARMS:
   identity=seal['candidates'][arm]['parameters']
   params[arm]=array(read(fit/identity['name'],{k:identity[k] for k in ('bytes','sha256')}),(4,49))
   deltas[arm]=params[arm]-theta0
   deployment[arm]=dict(w2=np.ascontiguousarray(params[arm][:,:48]),b2=np.ascontiguousarray(params[arm][:,48]))
  summary=[]
  for case in manifest['cases']:
   prefix=case['output_name']+'/';n=case['states'];start=time.process_time()
   if case['fit']:
    world=json_read(root/case['world']);fwd=array(gzip.decompress(read(root/case['forward50'])),(n,50))
    h=array(gzip.decompress(read(fit/(prefix+'H48.f64le.gz'))),(n,48))
    base=array(gzip.decompress(read(fit/(prefix+'OUT0_4.f64le.gz'))),(n,4))
    target=array(gzip.decompress(read(fit/(prefix+'TARGET4.f64le.gz'))),(n,4))
    valid=np.column_stack((np.asarray(world['masks'],dtype=bool)[:,1:4],np.ones(n,dtype=bool)))
    result['counts']['reused_hidden_rows']=result['counts'].get('reused_hidden_rows',0)+n
    need(words(base)==words(fwd[:,[1,2,3,7]]),'sealed train out0 identity')
   else:
    world,fwd,h,base=reconstruct(root,case,net,interfaces,result['counts']);target,valid=teacher(root,case,world)
    out.save(prefix+'H48.f64le.gz',gzip.compress(words(h),mtime=0))
    out.save(prefix+'OUT0_4.f64le.gz',gzip.compress(words(base),mtime=0))
    out.save(prefix+'TARGET4.f64le.gz',gzip.compress(words(target),mtime=0))
   control_start=time.process_time()
   for i in range(n):
    result['counts']['cached_parent_head_calls_started']=result['counts'].get('cached_parent_head_calls_started',0)+1
    control=interfaces.cached_head(net,h[i])
    result['counts']['cached_parent_head_calls_completed']=result['counts'].get('cached_parent_head_calls_completed',0)+1
    need(words(control)==words(base[i]),'same cached-hidden buffer parent out4 identity')
    need(words(out8(control,interfaces))==words(fwd[i,:8]),'same cached-hidden parent full out8 identity')
   result['counts']['cached_parent_control_CPU_seconds']=result['counts'].get('cached_parent_control_CPU_seconds',0.)+time.process_time()-control_start
   baseline=bytes(first(row[:6],mask) for row,mask in zip(fwd,world['masks']))
   out.save(prefix+'E6_BASELINE_ACTIONS.u8',baseline)
   row={k:case[k] for k in ('case_id','output_name','group','split','states','fit','ordinal')};row['arms']={}
   baseline_mse=[]
   for j in range(4):
    selected=np.flatnonzero(valid[:,j]);baseline_mse.append(float(np.sum((base[selected,j]-target[selected,j])**2))/(8*len(selected)) if len(selected) else 0.)
   row['baseline_teacher_half_mse_by_head']=baseline_mse;row['baseline_teacher_half_mse']=sum(baseline_mse)
   for arm in ARMS:
    theta=params[arm];new8=np.empty((n,8));surrogate4=np.empty((n,4));acts=bytearray();errors=[];word_differences=0
    for i,mask in enumerate(world['masks']):
     result['counts']['actual_head_calls_started']=result['counts'].get('actual_head_calls_started',0)+1
     predicted=interfaces.cached_head(deployment[arm],h[i])
     result['counts']['actual_head_calls_completed']=result['counts'].get('actual_head_calls_completed',0)+1
     surrogate=base[i]+mm(deltas[arm],np.r_[h[i],1.])
     surrogate4[i]=surrogate
     errors.append(float(np.max(np.abs(predicted-surrogate))))
     word_differences+=int(np.count_nonzero(np.asarray(predicted,dtype='<f8').view('<u8')!=np.asarray(surrogate,dtype='<f8').view('<u8')))
     new8[i]=out8(predicted,interfaces);acts.append(first(new8[i,:6],mask))
    out.save(prefix+arm+'_TAIL8.f64le.gz',gzip.compress(words(new8),mtime=0))
    out.save(prefix+arm+'_ACTIONS.u8',bytes(acts))
    out4=new8[:,[1,2,3,7]];mse=[];surrogate_mse=[]
    for j in range(4):
     selected=np.flatnonzero(valid[:,j]);mse.append(float(np.sum((out4[selected,j]-target[selected,j])**2))/(8*len(selected)) if len(selected) else 0.)
     surrogate_mse.append(float(np.sum((surrogate4[selected,j]-target[selected,j])**2))/(8*len(selected)) if len(selected) else 0.)
    row['arms'][arm]=dict(changed_actions=sum(a!=b for a,b in zip(acts,baseline)),teacher_half_mse_by_head=mse,
      teacher_half_mse=sum(mse),surrogate_deployment_max_absolute=max(errors),surrogate_deployment_unequal_out4_words=word_differences,
      surrogate_teacher_half_mse_by_head=surrogate_mse,surrogate_teacher_half_mse=sum(surrogate_mse),
      actual_head_forwards=n,parameters=seal['candidates'][arm]['parameters'])
    result['counts']['actual_head_forwards']=result['counts'].get('actual_head_forwards',0)+n
   row['case_cpu_seconds']=time.process_time()-start;summary.append(row);out.json(prefix+'HEAD_SUMMARY.json',row);result['worlds']+=1
   if result['worlds']%25==0:print(json.dumps(dict(phase='apply-sealed',worlds=result['worlds'])),flush=True)
  need(result['worlds']==305,'all fixed worlds')
  need(result['counts']['actual_head_forwards']==939477 and result['counts']['hidden_rows']==57227 and result['counts']['reused_hidden_rows']==76984,'predeclared reconstruction/forward counts')
  need(result['counts']['actual_head_calls_started']==result['counts']['actual_head_calls_completed']==939477,'complete original-AST NumPy head-call counts')
  need(result['counts']['qualified_X85_words_checked']==2448935,'all qualified64 X85 words')
  need(result['counts']['cached_parent_head_calls_started']==result['counts']['cached_parent_head_calls_completed']==134211,'all same-buffer parent controls')
  after=numerical_profile(root);need(after==profile,'numeric profile unchanged through application')
  out.json('NUMERICAL_PROFILE_AFTER.json',after);out.json('ALL_CASE_HEAD_SUMMARIES.json',summary)
  actionpins={x['name']:{k:x[k] for k in ('bytes','sha256')} for x in out.manifest if x['name'].endswith('_ACTIONS.u8')}
  need(len(actionpins)==305*8,'all seven candidate and one baseline action tables')
  out.json('SEALED_ACTIONS.json',dict(schema='hepta.own-c-head196.all-actions-sealed.v2',
   source_protocol_sha256=pin(read(root/'PROTOCOL.json'))['sha256'],parameters_seal=pin(read(fit/'SEALED_PARAMETERS.json')),
   actions=actionpins,worlds=305,states=134211,independent_law_evaluation_payloads_read=False))
  solver_reports=json_read(fit/'SOLVER_REPORTS.json')
  result.update(completed=True,states=sum(x['states'] for x in manifest['cases']),arithmetic_audit=interfaces.arithmetic_audit,
   max_surrogate_deployment_difference={a:max(r['arms'][a]['surrogate_deployment_max_absolute'] for r in summary) for a in ARMS},
   group_teacher_loss={g:{a:sum(r['arms'][a]['teacher_half_mse'] for r in summary if r['group']==g)/sum(r['group']==g for r in summary) for a in ARMS} for g in ('development177','previous_validation64','new_confirmation64')},
   group_baseline_teacher_loss={g:sum(r['baseline_teacher_half_mse'] for r in summary if r['group']==g)/sum(r['group']==g for r in summary) for g in ('development177','previous_validation64','new_confirmation64')},
   development_row_surrogate_objective_minus_stored_Gram_objective={a:sum(r['arms'][a]['surrogate_teacher_half_mse'] for r in summary if r['fit'])/177+0.5*0.001*float(np.sum(deltas[a]*deltas[a]))-solver_reports[a]['objective_after_serialization'] for a in ARMS})
 except BaseException as e:result['error']=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
 audit_events=len(events);audit_file=out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),read_files=sorted(opened),scope='snapshot before final metadata writes; Python opens only'))
 result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,python_open_audit=audit_file,python_open_event_count=audit_events)
 out.json('RESULT.json',result);out.finish()
 print(json.dumps({k:result[k] for k in ('completed','worlds','cpu_seconds','wall_seconds')}),flush=True)
 return 0 if result['completed'] else 1
if __name__=='__main__':
 sys.set_int_max_str_digits(50000);raise SystemExit(main(sys.argv[1]))

