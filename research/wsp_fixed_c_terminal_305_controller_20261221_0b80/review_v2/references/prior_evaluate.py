"""Evaluate sealed policies; truth is confined to this process."""
from pathlib import Path
from fractions import Fraction as F
import gzip,json,sys,time,traceback
import exact_graph
import value_core as core
from event_io import Writer,need,pin,read,json_read,jb,values,scalar,compare
ARMS=('e6','r3','point_A','robust_A','terminal_B','joint_C')
LAWS=('learned','independent')

def verify_max_witness(law,saved,actions):
    v=list(map(F,saved['values']));n=law['n'];legal_q=edges=0
    need(len(v)==len(saved['q'])==len(saved['gaps'])==len(saved['optimal_actions_bitset'])==n,'full C witness axes')
    for i in range(n):
        q=[]
        for a,good in enumerate(law['masks'][i]):
            if not good:q.append(None);continue
            legal_q+=1
            if a in (0,4,5):rhs=law['rewards'][i][a]
            else:
                rhs=sum((p*(v[j]-fee) for p,j,fee in law['edges'][i][a]),F(0));edges+=len(law['edges'][i][a])
            q.append(rhs)
        optimum=max(x for x in q if x is not None)
        indices=[a for a,x in enumerate(q) if x==optimum]
        need(v[i]==optimum,'saved V Bellman maximum')
        need(saved['q'][i]==[None if x is None else str(x) for x in q],'all six C Q witness')
        need(saved['gaps'][i]==[None if x is None else str(optimum-x) for x in q],'all C gaps witness')
        need(saved['optimal_actions_bitset'][i]==sum(1<<a for a in indices),'all C optimal actions witness')
        need(actions[i]==indices[0],'C first-legal exact optimum')
    return dict(states=n,legal_Q=legal_q,edge_terms=edges,new_maxDP=0,passed=True)

def aggregate(rows):
    result={};groups={'all':rows}
    for key in ('development177','previous_validation64','new_confirmation64'):
        chosen=[r for r in rows if r['group']==key]
        if chosen:groups[key]=chosen
    for split in ('iid','ood','old'):
        chosen=[r for r in rows if r['split']==split]
        if chosen:groups[split]=chosen
    for group,selected in groups.items():
        gr={'worlds':len(selected),'arms':{}}
        for arm in ARMS:
            a={'changed_actions':sum(r['changed_actions'][arm] for r in selected),'laws':{}}
            for law in LAWS:
                data=[r['laws'][law][arm] for r in selected];report={}
                for sem in ('legacy','posterior_canonical'):
                    report[sem]={}
                    for base in ('e6','r3'):
                        ds=[x[sem]['comparisons'][base] for x in data];gs=[F(x['root']['exact']) for x in ds]
                        report[sem][base]=dict(negative_roots=sum(x<0 for x in gs),positive_roots=sum(x>0 for x in gs),
                            zero_roots=sum(x==0 for x in gs),negative_states=sum(x['negative_states'] for x in ds),
                            positive_states=sum(x['positive_states'] for x in ds),
                            mean_root_gain=scalar(sum(gs,F(0))/len(gs)),worst_root=scalar(min(gs)))
                report['risk']={b:dict(cvar95_worse_roots=sum(F(x['cvar95_difference'][b]['exact'])>0 for x in data),
                    cvar95_better_roots=sum(F(x['cvar95_difference'][b]['exact'])<0 for x in data)) for b in ('e6','r3')}
                gs=[F(x['legacy']['comparisons']['e6']['root']['exact']) for x in data];cs=[F(x['calls']['exact']) for x in data]
                report['cost']=dict(mean_calls=scalar(sum(cs,F(0))/len(cs)),
                    mean_first_hit=scalar(sum((F(x['first_hit']['exact']) for x in data),F(0))/len(data)),
                    mixture_break_even_per_call=scalar(sum(gs,F(0))/sum(cs,F(0))),
                    all_root_common_price_ceiling=scalar(min(g/c for g,c in zip(gs,cs))))
                a['laws'][law]=report
            a['all_state_value_gate']=all(a['laws'][l][s][b]['negative_states']==0 for l in LAWS for s in ('legacy','posterior_canonical') for b in ('e6','r3'))
            a['root_CVaR95_gate']=all(a['laws'][l]['risk'][b]['cvar95_worse_roots']==0 for l in LAWS for b in ('e6','r3'))
            gr['arms'][arm]=a
        result[group]=gr
    return result

def main(root):
    started,cpu=time.monotonic(),time.process_time();root=Path(root).resolve()
    mraw=read(root/'EVALUATION_INPUT_MANIFEST.json');manifest=json.loads(mraw)
    candidate=root/'candidate';need(json_read(candidate/'RESULT.json')['completed'],'candidate sealed success')
    for e in json_read(candidate/'OUTPUT_MANIFEST.json'):read(candidate/e['name'],{k:e[k] for k in ('bytes','sha256')})
    for path,identity in manifest['inputs'].items():read(root/path,identity)
    prior_output=sum(p.stat().st_size for p in candidate.rglob('*') if p.is_file())
    out=Writer(root/'evaluation',cap=536870912-prior_output);rows=[]
    counts=dict(legacy_new_dp=0,legacy_reused=0,posterior_canonical_dp=0,complete_pmf=0,C_graph_identities=0,A_identities=0)
    result=dict(completed=False,input_manifest=pin(mraw),actor_calls=0,gradient_steps=0,production_NDU_qualified=False)
    try:
        for case in manifest['cases']:
            prefix=case['output_name']+'/';world=json_read(root/case['world']);n=len(world['states'])
            own=json_read(candidate/(prefix+'C_RAW_OWN_GRAPH.json.gz'))
            need(jb(own)==jb(world['raw_laws']['learned']),'C/learned graph numeric-word identity')
            counts['C_graph_identities']+=1
            out.json(prefix+'C_GRAPH_IDENTITY.json',dict(equal=True,candidate_raw=pin(jb(own)),
                evaluation_raw=pin(jb(world['raw_laws']['learned'])),scope='legacy terminal-word canonical graph only'))
            actions={a:read(candidate/(prefix+a+'_ACTIONS.u8')) for a in ARMS}
            interval_rows=json_read(candidate/(prefix+'ROBUST_INTERVALS.json.gz'))
            changed={a:{i for i,(x,y) in enumerate(zip(actions[a],actions['e6'])) if x!=y} for a in ARMS}
            row={k:case[k] for k in ('case_id','output_name','group','split','states','ordinal')}
            row.update(changed_actions={a:len(changed[a]) for a in ARMS},laws={})
            for lname in LAWS:
                rawlaw=world['raw_laws'][lname];law=core.parse_law(rawlaw,world['states'],world['masks'])
                posterior=[F(float(p)) for p in rawlaw['posterior']]
                if lname=='learned':
                    for i,bound in interval_rows.items():
                        need(F(bound['legacy_lower'])<=posterior[int(i)]<=F(bound['legacy_upper']),
                             'stored learned posterior covered by legacy envelope')
                canonical=exact_graph.posterior_canonical(law,posterior)
                legacy,proper,pmfs,details={},{},{},{}
                for a in ARMS:
                    reuse=case.get('legacy_reuse',{}).get(a,{}).get(lname)
                    if reuse:
                        if a not in ('e6','r3'):
                            need(actions[a]==read(root/case['action_reuse'][a]),'old semantic action identity')
                        legacy[a]=values(root/reuse);counts['legacy_reused']+=1
                    else:
                        legacy[a]=core.evaluate_policy(law,actions[a],changed[a])[0];counts['legacy_new_dp']+=1
                    v,hit,calls,cont=core.evaluate_policy(canonical,actions[a],changed[a])
                    counts['posterior_canonical_dp']+=1;proper[a]=v;details[a]=(hit,calls,cont)
                    p=exact_graph.complete_pmf(law,posterior,actions[a],changed[a]);pmfs[a]=p;counts['complete_pmf']+=1
                    need(p['mean']==v[0],'PMF/canonical exact root mean')
                    need(p['calls']==calls[0] and p['continuation']==cont[0],'independent call identity')
                    need(sum(p['firsthit'].values(),F(0))==hit[0],'independent first-hit identity')
                    out.json(prefix+a+'_'+lname+'_LEGACY_VALUES.json.gz',dict(values_exact=list(map(str,legacy[a]))))
                    out.json(prefix+a+'_'+lname+'_CANONICAL_VALUES.json.gz',dict(values_exact=list(map(str,v))))
                    out.json(prefix+a+'_'+lname+'_COMPLETE_PMF.json.gz',dict(
                        payoff=[dict(payoff=str(r),mass=str(m)) for r,m in sorted(p['payoff'].items())],
                        occupancy_exact=list(map(str,p['occupancy'])),firsthit_exact={str(i):str(x) for i,x in p['firsthit'].items()},
                        mean=scalar(p['mean']),cvar95=scalar(p['cvar95']),bucket_entries=p['bucket_entries'],path_edges=p['path_edges']))
                if lname=='learned':
                    saved=json_read(candidate/(prefix+'C_OPTIMAL.json.gz'))
                    need(saved['raw_graph_sha256']==pin(jb(own))['sha256'],'C raw graph declaration')
                    witness_start=time.process_time()
                    witness=verify_max_witness(law,saved,actions['joint_C'])
                    witness['cpu_seconds']=time.process_time()-witness_start
                    out.json(prefix+'C_FULL_BELLMAN_WITNESS.json',witness)
                    counts['C_Bellman_witness_states']=counts.get('C_Bellman_witness_states',0)+witness['states']
                    counts['C_Bellman_witness_legal_Q']=counts.get('C_Bellman_witness_legal_Q',0)+witness['legal_Q']
                    need(legacy['joint_C']==list(map(F,saved['values'])),'C value witness matches evaluated policy')
                law_summary={}
                for a in ARMS:
                    p=pmfs[a];hit,calls,cont=details[a]
                    if a in ('point_A','robust_A'):
                        need(p['occupancy']==pmfs['e6']['occupancy'] and p['fees']==pmfs['e6']['fees'],'A occupancy/fee identity')
                        need(calls==details['e6'][1] and cont==details['e6'][2],'A all-state decision identity')
                        advantage=sum((pmfs['e6']['occupancy'][i]*(law['rewards'][i][actions[a][i]]-law['rewards'][i][actions['e6'][i]]) for i in changed[a]),F(0))
                        need(advantage==legacy[a][0]-legacy['e6'][0],'A root terminal advantage identity')
                        counts['A_identities']+=1
                    gain=legacy[a][0]-legacy['e6'][0]
                    law_summary[a]=dict(
                        legacy=dict(root_value=scalar(legacy[a][0]),comparisons={b:compare(legacy[a],legacy[b]) for b in ('e6','r3')}),
                        posterior_canonical=dict(root_value=scalar(proper[a][0]),comparisons={b:compare(proper[a],proper[b]) for b in ('e6','r3')}),
                        canonical_minus_legacy_root=scalar(proper[a][0]-legacy[a][0]),
                        canonical_minus_legacy_max_absolute=scalar(max(abs(x-y) for x,y in zip(proper[a],legacy[a]))),
                        calls=scalar(calls[0]),continuation=scalar(cont[0]),first_hit=scalar(hit[0]),
                        task_fees=scalar(p['fees']),terminal_certificate_calls=scalar(p['terminal_certificate_calls']),
                        break_even_per_inclusive_call=scalar(gain/calls[0]),
                        break_even_per_terminal_certificate=(scalar(gain/p['terminal_certificate_calls']) if p['terminal_certificate_calls'] else None),
                        cvar95=scalar(p['cvar95']),cvar95_difference={b:scalar(p['cvar95']-pmfs[b]['cvar95']) for b in ('e6','r3')})
                row['laws'][lname]=law_summary
            rows.append(row);out.json(prefix+'SUMMARY.json',row)
            if len(rows)%25==0:print(json.dumps(dict(phase='evaluate',worlds=len(rows))),flush=True)
        ag=aggregate(rows);gates={}
        for a in ARMS[2:]:
            value=ag['all']['arms'][a]['all_state_value_gate']
            strict=all(F(ag[s]['arms'][a]['laws'][l][sem]['e6']['mean_root_gain']['exact'])>0
                for s in ('iid','ood') if s in ag for l in LAWS for sem in ('legacy','posterior_canonical'))
            risk=ag['all']['arms'][a]['root_CVaR95_gate']
            gates[a]=dict(value_nonregression=value,strict_split_mean=strict,risk_nonregression=risk,
                          zero_extra_price_finite_law_gate=value and strict and risk)
        result.update(completed=True,worlds=len(rows),states=sum(x['states'] for x in rows),aggregate=ag,gates=gates)
        out.json('ALL_CASE_SUMMARIES.json',rows)
    except BaseException as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
    result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,counts=counts,value_core_counts=dict(core.COUNTS))
    out.json('RESULT.json',result);out.finish()
    print(json.dumps(dict(completed=result['completed'],worlds=len(rows),counts=counts,cpu_seconds=result['cpu_seconds'])),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':
    sys.set_int_max_str_digits(50000)
    raise SystemExit(main(sys.argv[1]))
