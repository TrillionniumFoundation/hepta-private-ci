"""Evaluate sealed fixed-shape heads on exact legacy/canonical laws and binary PMFs."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,sys,time,traceback
import exact_graph
import value_core as core
from event_io import need,pin,read,json_read,jb,values,scalar,compare
from bounded_io import Writer
from resource_contract import PHASE_CAPS
from prior_evaluate import verify_max_witness
from io_contract import install_scope
ARMS=('direct_q147','direct_belief49','direct_joint196','pgd20','pgd100','pgd500','pgd2000')
LAWS=('learned','independent')
def aggregate(rows):
 groups={'all':rows}
 for g in ('development177','previous_validation64','new_confirmation64'):
  groups[g]=[x for x in rows if x['group']==g]
 for s in ('iid','ood','old'):groups[s]=[x for x in rows if x['split']==s]
 report={}
 for name,selected in groups.items():
  if not selected:continue
  gr={'worlds':len(selected),'arms':{}}
  for arm in ARMS:
   ar={'changed_actions':sum(x['changed_actions'][arm] for x in selected),'laws':{}}
   for law in LAWS:
    data=[x['laws'][law][arm] for x in selected];lr={}
    for semantics in ('legacy','posterior_canonical'):
     lr[semantics]={}
     for base in ('e6','r3'):
      pairs=[d[semantics]['comparisons'][base] for d in data];gains=[F(d['root']['exact']) for d in pairs]
      lr[semantics][base]=dict(negative_roots=sum(x<0 for x in gains),positive_roots=sum(x>0 for x in gains),zero_roots=sum(x==0 for x in gains),
       negative_states=sum(x['negative_states'] for x in pairs),positive_states=sum(x['positive_states'] for x in pairs),
       mean_root_gain=scalar(sum(gains,F(0))/len(gains)),worst_root_gain=scalar(min(gains)))
    lr['risk']={b:dict(cvar95_worse_roots=sum(F(d['cvar95_difference'][b]['exact'])>0 for d in data),
      cvar95_better_roots=sum(F(d['cvar95_difference'][b]['exact'])<0 for d in data)) for b in ('e6','r3')}
    lr['cost']=dict(mean_calls=scalar(sum((F(d['calls']['exact']) for d in data),F(0))/len(data)),
     mean_task_fees=scalar(sum((F(d['task_fees']['exact']) for d in data),F(0))/len(data)),
     mean_call_delta={b:scalar(sum((F(d['call_delta'][b]['exact']) for d in data),F(0))/len(data)) for b in ('e6','r3')},
     actual_model_compute_price_available=False)
    ar['laws'][law]=lr
   ar['finite_value_nonregression']=all(ar['laws'][l][s][b]['negative_states']==0 for l in LAWS for s in ('legacy','posterior_canonical') for b in ('e6','r3'))
   ar['finite_root_risk_nonregression']=all(ar['laws'][l]['risk'][b]['cvar95_worse_roots']==0 for l in LAWS for b in ('e6','r3'))
   ar['production_NDU_qualified']=False;gr['arms'][arm]=ar
  report[name]=gr
 return report
def main(root):
 root=Path(root).resolve();started,cpu=time.monotonic(),time.process_time()
 allowed=json_read(root/'INPUT_MANIFEST.json')
 fit=root/'fit';applied=root/'applied'
 out=Writer(root/'evaluation',cap=PHASE_CAPS['evaluation']['output_bytes']);rows=[];counts=dict(legacy_DP=0,canonical_DP=0,complete_PMF=0,baseline_values_reused=0,baseline_PMF_reused=0,learned_regret_identities=0)
 result=dict(completed=False,worlds=0,Actor_calls=0,fit_steps=0,production_NDU_qualified=False)
 events=[];opened=set()
 try:
  need(json_read(fit/'RESULT.json')['completed'] and json_read(applied/'RESULT.json')['completed'],'all weights and actions sealed first')
  seal=json_read(fit/'SEALED_PARAMETERS.json');need(set(seal['candidates'])==set(ARMS),'all seven parameter identities')
  permitted=[root/p for p in allowed['apply_inputs']]
  for directory in (fit,applied):
   permitted.append(directory/'OUTPUT_MANIFEST.json')
   for x in json_read(directory/'OUTPUT_MANIFEST.json'):
    read(directory/x['name'],{k:x[k] for k in ('bytes','sha256')});permitted.append(directory/x['name'])
  protocol=json_read(root/'PROTOCOL.json')
  action_seal=json_read(applied/'SEALED_ACTIONS.json')
  need(action_seal['schema']=='hepta.own-c-head196.all-actions-sealed.v3' and action_seal['worlds']==305,'all305 actions sealed')
  need(action_seal['source_protocol_sha256']==pin(read(root/'PROTOCOL.json'))['sha256'],'current continuation action protocol')
  need(action_seal['original_fit_protocol_sha256']==seal['source_protocol_sha256']==protocol['fit_binding']['original_protocol_sha256'],'original sealed fit source protocol')
  need(pin(read(fit/'SEALED_PARAMETERS.json'))==protocol['fit_binding']['parameters_seal'],'same fixed original seven parameters')
  need(action_seal['parameters_seal']==pin(read(fit/'SEALED_PARAMETERS.json')) and len(action_seal['actions'])==2440,'same seven parameters and complete action count')
  for name,identity in action_seal['actions'].items():read(applied/name,identity)
  for name,identity in protocol['source_files'].items():read(root/name,identity);permitted.append(root/name)
  declaration_raw=read(root/'EVALUATION_DECLARED_INPUTS.json');declaration=json.loads(declaration_raw)
  permitted += [root/'INPUT_MANIFEST.json',root/'PROTOCOL.json',root/'EVALUATION_DECLARED_INPUTS.json']
  permitted += list(declaration['declared_inputs'])
  events,opened=install_scope(permitted,out.root,allowed['dependency_read_directories'])
  # First actual opening of independent-law or prior evaluation payload occurs only here.
  for path,identity in declaration['declared_inputs'].items():read(Path(path),identity)
  ecase={x['output_name']:x for x in declaration['cases']}
  for case in allowed['cases']:
   prefix=case['output_name']+'/';ec=ecase[case['output_name']];world=json_read(Path(ec['world']));n=case['states']
   public=json_read(root/case['world'])
   need({k:world[k] for k in ('public','states','masks','root')}==public,'allowed/evaluation complete world identity')
   own=json_read(root/case['teacher_graph']);optimal=json_read(root/case['teacher_optimal'])
   need(jb(own)==jb(world['raw_laws']['learned']),'own C/learned raw numeric word identity')
   actions={a:read(applied/(prefix+a+'_ACTIONS.u8')) for a in ARMS}
   baseline_actions={b:read(Path(ec['baselines'][b]['actions'])) for b in ('e6','r3')}
   need(baseline_actions['e6']==read(applied/(prefix+'E6_BASELINE_ACTIONS.u8')),'E6 derived/cached action bytes')
   need(all(len(x)==n for x in actions.values()) and all(len(x)==n for x in baseline_actions.values()),'complete action axes')
   changed={a:{i for i,(x,y) in enumerate(zip(actions[a],baseline_actions['e6'])) if x!=y} for a in ARMS}
   cached_summary=json_read(Path(ec['summary']))
   row={k:case[k] for k in ('case_id','output_name','group','split','states','ordinal')}
   row.update(changed_actions={a:len(changed[a]) for a in ARMS},laws={})
   for lname in LAWS:
    rawlaw=world['raw_laws'][lname];law=core.parse_law(rawlaw,world['states'],world['masks'])
    posterior=[F(float(p)) for p in rawlaw['posterior']];canonical=exact_graph.posterior_canonical(law,posterior)
    base_legacy={};base_canonical={};base_risk={};base_calls={};base_fees={}
    for b in ('e6','r3'):
     paths=ec['baselines'][b];base_legacy[b]=values(Path(paths['legacy'][lname]));base_canonical[b]=values(Path(paths['canonical'][lname]))
     counts['baseline_values_reused']+=2
     saved=json_read(Path(paths['pmf'][lname]));payoff={F(x['payoff']):F(x['mass']) for x in saved['payoff']}
     need(sum(payoff.values(),F(0))==1,'cached baseline complete binary PMF')
     mean=sum((x*p for x,p in payoff.items()),F(0));need(mean==base_canonical[b][0]==F(saved['mean']['exact']),'cached PMF/value identity')
     risk=core.cvar_loss(payoff,F(95,100));need(risk==F(saved['cvar95']['exact']),'cached baseline CVaR')
     summary=cached_summary['laws'][lname][b];base_calls[b]=F(summary['calls']['exact']);base_fees[b]=F(summary['task_fees']['exact'])
     need(base_calls[b]==sum(map(F,saved['occupancy_exact']),F(0)),'cached occupancy/calls')
     base_risk[b]=risk;counts['baseline_PMF_reused']+=1
    if lname=='learned':
     cbits=optimal['optimal_actions_bitset'];cactions=bytes((int(b)&-int(b)).bit_length()-1 for b in cbits)
     witness=verify_max_witness(law,optimal,cactions);out.json(prefix+'C_FULL_BELLMAN_WITNESS.json',witness)
     cvalues=list(map(F,optimal['values']))
    detail={}
    for arm in ARMS:
     legacy=core.evaluate_policy(law,actions[arm],changed[arm])[0];counts['legacy_DP']+=1
     value,hit,calls,cont=core.evaluate_policy(canonical,actions[arm],changed[arm]);counts['canonical_DP']+=1
     pmf=exact_graph.complete_pmf(law,posterior,actions[arm],changed[arm]);counts['complete_PMF']+=1
     need(pmf['mean']==value[0] and pmf['calls']==calls[0] and pmf['continuation']==cont[0],'independent PMF/value/call identity')
     need(sum(pmf['firsthit'].values(),F(0))==hit[0],'independent first-hit identity')
     out.json(prefix+arm+'_'+lname+'_LEGACY_VALUES.json.gz',dict(values_exact=list(map(str,legacy))))
     out.json(prefix+arm+'_'+lname+'_CANONICAL_VALUES.json.gz',dict(values_exact=list(map(str,value))))
     out.json(prefix+arm+'_'+lname+'_COMPLETE_PMF.json.gz',dict(payoff=[dict(payoff=str(v),mass=str(p)) for v,p in sorted(pmf['payoff'].items())],
      occupancy_exact=list(map(str,pmf['occupancy'])),firsthit_exact={str(i):str(x) for i,x in pmf['firsthit'].items()},
      mean=scalar(pmf['mean']),cvar95=scalar(pmf['cvar95']),calls=scalar(pmf['calls']),continuation=scalar(pmf['continuation']),
      task_fees=scalar(pmf['fees']),bucket_entries=pmf['bucket_entries'],path_edges=pmf['path_edges']))
     regret=None
     if lname=='learned':
      total=terminal=continuation=F(0);terms=[]
      for i,(a,occ) in enumerate(zip(actions[arm],pmf['occupancy'])):
       q=optimal['q'][i][a];need(q is not None,'legal selected teacher Q')
       gap=cvalues[i]-F(q);need(gap>=0,'C optimal action gap')
       contribution=occ*gap;total+=contribution
       if a in (0,4,5):terminal+=contribution
       else:continuation+=contribution
       terms.append(dict(state=i,action=a,occupancy=str(occ),gap=str(gap),contribution=str(contribution)))
      need(total==terminal+continuation==cvalues[0]-legacy[0],'exact learned C occupancy regret identity')
      regret=dict(total=scalar(total),terminal=scalar(terminal),continuation=scalar(continuation),scope='same normalized legacy own-C/learned graph only')
      out.json(prefix+arm+'_C_REGRET.json.gz',dict(summary=regret,terms=terms));counts['learned_regret_identities']+=1
     gain=legacy[0]-base_legacy['e6'][0]
     detail[arm]=dict(legacy=dict(root_value=scalar(legacy[0]),comparisons={b:compare(legacy,base_legacy[b]) for b in ('e6','r3')}),
      posterior_canonical=dict(root_value=scalar(value[0]),comparisons={b:compare(value,base_canonical[b]) for b in ('e6','r3')}),
      cvar95=scalar(pmf['cvar95']),cvar95_difference={b:scalar(pmf['cvar95']-base_risk[b]) for b in ('e6','r3')},
      calls=scalar(calls[0]),continuation=scalar(cont[0]),first_hit=scalar(hit[0]),task_fees=scalar(pmf['fees']),
      call_delta={b:scalar(calls[0]-base_calls[b]) for b in ('e6','r3')},task_fee_delta={b:scalar(pmf['fees']-base_fees[b]) for b in ('e6','r3')},
      canonical_minus_legacy_root=scalar(value[0]-legacy[0]),C_regret=regret,
      hypothetical_additional_candidate_charge_ceiling=scalar(gain/calls[0]),
      hypothetical_charge_scope='additional candidate-only charge per inclusive decision; not registered production pricing',
      actual_model_compute_price_available=False)
    row['laws'][lname]=detail
   rows.append(row);result['worlds']+=1;out.json(prefix+'SUMMARY.json',row)
   if result['worlds']%25==0:print(json.dumps(dict(phase='exact-evaluate',worlds=result['worlds'])),flush=True)
  need(len(rows)==305,'all old305 worlds')
  need(counts==dict(legacy_DP=4270,canonical_DP=4270,complete_PMF=4270,baseline_values_reused=2440,baseline_PMF_reused=1220,learned_regret_identities=2135),'predeclared exact evaluation counts')
  result.update(completed=True,aggregate=aggregate(rows),all_worlds_previously_exposed=True,new_worlds=0)
  out.json('ALL_CASE_SUMMARIES.json.gz',rows)
 except BaseException as e:result['error']=dict(type=type(e).__name__,message=str(e),traceback=traceback.format_exc())
 audit_events=len(events);audit_file=out.json('PYTHON_OPEN_AUDIT.json.gz',dict(events=events.copy(),read_files=sorted(opened),scope='snapshot before final metadata writes; Python opens only'))
 result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,counts=counts,value_core_counts=dict(core.COUNTS),python_open_audit=audit_file,python_open_event_count=audit_events)
 out.json('RESULT.json',result);out.finish()
 print(json.dumps(dict(completed=result['completed'],worlds=result['worlds'],cpu_seconds=result['cpu_seconds'],counts=counts)),flush=True)
 return 0 if result['completed'] else 1
if __name__=='__main__':
 sys.set_int_max_str_digits(50000);raise SystemExit(main(sys.argv[1]))

