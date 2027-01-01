"""Actual serialized actions and exact original-DAG lower-bound replay."""
from prepare import *
import exact_graph

def action_check(theta,theta0,records,phi,selected,support,p):
    interface=mc.head_programs.load(DEP/'pinned_source/pinned',np)
    oldnet,newnet=mc.network(theta0),mc.network(theta);actions=[];violations=[]
    guards=set(support['guards']);events=set(support['eligible']);allowed=set(support['global_allowed'])
    assert mc.words(theta[[0,2,3]])==mc.words(theta0[[0,2,3]])
    frozen=0;crossings=[]
    for i,(r,row) in enumerate(zip(records,phi)):
        old=interface.cached_head(oldnet,row[:48]);new=interface.cached_head(newnet,row[:48])
        frozen+=int(np.count_nonzero(old[[0,2,3]].view('<u8')!=new[[0,2,3]].view('<u8')))
        q=mc.out8(new,interface);a=mc.first(q,r['mask']);actions.append(a)
        assert mc.first(mc.out8(old,interface),r['mask'])==r['parent']
        if a!=r['parent']:
            crossings.append(i)
            if i not in allowed:violations.append(dict(record=i,reason='forbidden actual crossing'))
        if i in events or i in guards:
            desired=r['alternative'] if i in selected else r['parent']
            other=r['parent'] if i in selected else r['alternative']
            margin=F(p['target_margin']) if i in selected else F(r['retention_margin'])
            if a!=desired or F(float(q[desired]))-F(float(q[other]))<margin:
                violations.append(dict(record=i,reason='actual action or margin',desired=desired,actual=a))
    exact_delta=[F(float(a))-F(float(b)) for a,b in zip(theta[1],theta0[1])]
    radius=sum((v*v for v in exact_delta),F(0))<=F(p['radius'])**2
    box=all(abs(v)<=F(p['radius'])/7 for v in exact_delta)
    return actions,dict(passed=not violations and frozen==0 and radius and box,violations=violations,
       changed_actions=len(crossings),changed_records=crossings,frozen_output_word_differences=frozen,
       exact_radius_pass=radius,exact_box_pass=box,head_forward_calls=2*len(records))

def exact_flow(flow,events,selected,records):
    answer={}
    for law,g in flow.items():
        mass={i:F(g['root'].get(str(i),'0')) for i in events};y={};t={};byworld={}
        for i in events:
            assert 0<=mass[i]<=F(g['occupancy'][str(i)])
            y[i]=mass[i] if i in selected else F(0);t[i]=mass[i]-y[i]
            for j,prob in g['transitions'][str(i)].items():mass[int(j)]+=t[i]*F(prob)
            world=records[i]['world'];byworld[world]=byworld.get(world,F(0))+y[i]*F(records[i]['utility_advantages'][law])
        answer[law]=dict(firsthit=y,unhit_continuation=t,byworld=byworld,
            mean_lower_bound=sum(byworld.values(),F(0))/177)
    return answer

def full_replay(writer,family,records,read_actions,flow_result,selected):
    manifest=mc.load(DEP/'INPUT_MANIFEST.json')
    reader=mc.Reader(HERE.parent/'materialized/Hepta_OwnC_Head196_Complete_Comparison_20261221_0b80.private.zip',manifest)
    byworld={}
    for i,r in enumerate(records):byworld.setdefault(r['world'],[]).append(i)
    totals={law:dict(gain=[],calls=[],risk=[]) for law in mc.LAWS};counts=dict(worlds=0,DP=0,PMF=0,state_checks=0,firsthit_checks=0)
    for case in manifest['cases']:
        if not case['fit']:continue
        reader.clear_world_cache();name=case['output_name'];world=reader.json(case['full_world'])
        baseline=reader.raw(case['baselines']['e6']['actions']);actions=bytearray(baseline)
        for i in byworld.get(name,[]):actions[records[i]['state']]=read_actions[i]
        changed={i for i,(a,b) in enumerate(zip(actions,baseline)) if a!=b};report={}
        writer.save('development_actions/'+name+'.u8',bytes(actions))
        for law in mc.LAWS:
            raw=world['raw_laws'][law];parsed=core.parse_law(raw,world['states'],world['masks'])
            posterior=[F(float(v)) for v in raw['posterior']];canonical=exact_graph.posterior_canonical(parsed,posterior)
            base=core.evaluate_policy(canonical,baseline,set());new=core.evaluate_policy(canonical,actions,changed)
            saved=reader.json(case['baselines']['e6']['canonical'][law])['values_exact'];assert base[0]==list(map(F,saved))
            assert all(v>=b for v,b in zip(new[0],base[0]))
            if family=='cost':assert all(v<=b for v,b in zip(new[2],base[2]))
            pmf=exact_graph.complete_pmf(parsed,posterior,actions,changed)
            assert pmf['mean']==new[0][0] and pmf['calls']==new[2][0]
            expected_first={records[i]['state']:flow_result[law]['firsthit'].get(i,F(0)) for i in byworld.get(name,[])}
            for state,mass in pmf['firsthit'].items():assert mass==expected_first.get(state,F(0));counts['firsthit_checks']+=1
            lower=flow_result[law]['byworld'].get(name,F(0));gain=new[0][0]-base[0][0]
            assert gain>=lower
            calls=new[2][0]-base[2][0]
            risk=pmf['cvar95']-F(reader.json(case['baselines']['e6']['pmf'][law])['cvar95']['exact'])
            for key,val in [('gain',gain),('calls',calls),('risk',risk)]:totals[law][key].append(val)
            report[law]=dict(root_gain=mc.scalar(gain),firsthit_lower_bound=mc.scalar(lower),call_delta=mc.scalar(calls),cvar95_delta=mc.scalar(risk))
            counts['DP']+=2;counts['PMF']+=1;counts['state_checks']+=len(actions)
        writer.json('development_values/'+name+'.json',report);counts['worlds']+=1
    assert counts['worlds']==177;reader.assert_stable();writer.json('READ_INPUTS.json',sorted(reader.read_files));reader.close()
    return dict(counts=counts,laws={law:{key:mc.scalar(sum(vals,F(0))/177) for key,vals in d.items()} for law,d in totals.items()},
        all_state_nonregression_both_laws=True,all_state_call_nonincrease_both_laws=family=='cost',
        firsthit_lower_bounds_verified=True)
