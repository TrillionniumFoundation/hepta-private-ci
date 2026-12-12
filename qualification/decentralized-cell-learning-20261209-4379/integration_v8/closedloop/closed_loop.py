"""Autonomous, read-only simulated report generation; no replay of historical calls."""
from rank import *
from archive_train import archive,TRAJECTORIES

PLAN=json.loads((D/'PROTOCOL.json').read_bytes())
ACTORS=PLAN['actors']+[json.loads((D/'ABLATION.json').read_bytes())['additional_actor']]
CONDITIONS=PLAN['conditions']


def choose(actor,models,state,tape,pointer):
    if actor=='return_now':return Choice('finish','')
    if actor=='reference_rule':return reference(state)
    if actor=='open_loop_control':return tape[pointer]
    if actor=='archive_with_mask':return models['archive'].choose(state,True)
    return models[actor].choose(state)


def run(actor,models,tools,view,target,condition,tape):
    s=State(target)
    moved=0
    touched=False
    lost=None
    reads=Counter()
    drops=0
    repeats=0
    delivered=set()
    diverged=False
    while True:
        a=choose(actor,models,s,tape if actor=='open_loop_control' else None,moved)
        if a not in s.choices():
            result='unbound'
            break
        if a!=reference(s):diverged=True
        if a.kind=='finish':
            result='returned'
            break
        if sum(reads.values())>=BUDGET:
            result='budget'
            break
        if a.kind=='order' and not touched and condition=='extra_profile':
            # Extra read caused by the test environment. Allow a free replan afterwards.
            a=Choice('user','current')
            touched=True
        else:moved+=1
        raw=issue(tools,view,s,a)
        reads[a.kind]+=1
        if a in delivered:repeats+=1
        if a.kind=='order' and condition in ('lost_once','lost_forever') and lost is None:
            lost=a
        if a==lost and (condition=='lost_forever' or not touched):
            touched=True
            raw=None
            drops+=1
        else:delivered.add(a)
        s.take(a,raw)
    return dict(result=result,complete=s.complete(),answer=s.answer() if result=='returned' else None,
                reads=reads,trigger=touched,elided=drops,repeated=repeats,divergence=diverged)


def assess(run,expected,condition):
    truth_value,bound,n=expected
    called=sum(run['reads'].values())
    fired=run['trigger']
    done=run['complete']
    equal=run['answer']==truth_value
    success=equal and done and run['result']=='returned'
    # A full report must actually observe every required order and product.
    if done:check(called>=bound and (not run['answer'] or equal),'truth discrepancy or call bound')
    if fired and condition=='lost_forever':check(not done,'unrecoverable observation')
    if n and done and condition in ('lost_once','extra_profile','lost_forever'):
        check(fired,'unreached perturbation')
    cost_floor=bound+int(bool(n) and condition in ('lost_once','extra_profile'))
    if success:check(called>=cost_floor,'cost floor')
    out=Counter(episodes=1,strict=int(success),exact=int(equal),complete=int(done),calls=called,
                users=run['reads']['user'],orders=run['reads']['order'],products=run['reads']['product'],
                budget_stop=int(run['result']=='budget'),unbound=int(run['result']=='unbound'),
                early_return=int(run['result']=='returned' and not done),
                terminal=int(run['result']=='returned'),triggered=int(fired),
                triggered_strict=int(success and fired),unobserved=run['elided'],
                repeat_reads=run['repeated'],policy_departures=int(run['divergence']),
                successes_after_departure=int(success and run['divergence']),
                strict_with_nonempty_history=int(success and n>0),nonempty_history=int(n>0),
                minimal_strict=int(success and called==cost_floor),completed_calls=called*int(success),
                extra_calls_success=int(success)*(called-cost_floor))
    check(out['early_return']+out['strict']+out['budget_stop']+out['unbound']==1,'terminal accounting')
    return out


def freeze(train,tools,db,lookup):
    demos=[]
    for p in train:
        for target in FILTERS:
            examples,_=demonstrate(tools,db,lookup[p],target)
            demos.extend(examples)
    labels,coverage=archive(set(train))
    pool=labels['g']+labels['s']
    learners=frozen_models(pool,demos)
    report=dict(demonstration_episodes=len(train)*len(FILTERS),demo_samples=len(demos),
                demo_training_tool_calls=len(demos)-len(train)*len(FILTERS),
                archive_samples=len(pool),archive_coverage=coverage,
                models={k:x.info for k,x in learners.items()},
                on_reference_training={k:diagnostic(x,demos) for k,x in learners.items()})
    return learners,report


def fingerprint(v):
    return sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).digest()


def evaluate(group,models,tools,db,lookup):
    # Historical choices are labels only and never reach the simulator dispatch path.
    historical,coverage=archive(set(group))
    forcing={name:{te:diagnostic(model,rows) for te,rows in historical.items()}
             for name,model in models.items()}
    tasks={mode:{a:Counter() for a in ACTORS} for mode in CONDITIONS}
    by_target={name:{a:Counter() for a in ACTORS} for name in FILTERS}
    ceilings=Counter()
    lower=[]
    balanced={mode:{a:Counter() for a in ACTORS} for mode in CONDITIONS}
    for p in group:
        uid=lookup[p]
        full={mode:{actor:True for actor in ACTORS} for mode in CONDITIONS}
        for target in FILTERS:
            expected=truth(db,uid,target)
            answer,bound,n=expected
            # Privileged reference-only tape, never exposed to a trained student.
            _,tape=demonstrate(tools,db,uid,target)
            lower.append(bound)
            ceilings['strict_clean_possible']+=bound<=BUDGET
            ceilings['strict_loss_once_possible']+=bound+int(n>0)<=BUDGET
            ceilings['strict_loss_forever_possible']+=int(n==0)
            ceilings['episodes']+=1
            ceilings['with_stock_comparison']+=int(answer.line_count>0)
            ceilings['with_positive_available_lines']+=int(answer.available_lines>0)
            results={}
            for mode in CONDITIONS:
                results[mode]={}
                for actor in ACTORS:
                    view=project(db,uid,mode=='reordered')
                    before=fingerprint(view)
                    reply=run(actor,models,tools,view,target,mode,tape)
                    check(fingerprint(view)==before,'read mutated view')
                    info=assess(reply,expected,mode)
                    tasks[mode][actor].update(info)
                    results[mode][actor]=info
                    if mode=='clean':
                        by_target[target][actor].update(info)
                        check(not info['triggered'],'unexpected fault')
                    else:
                        previous=results['clean'][actor]['strict']
                        paired=balanced[mode][actor]
                        paired['both_success']+=previous and info['strict']
                        paired['clean_only']+=previous and not info['strict']
                        paired['changed_only']+=not previous and info['strict']
                        paired['both_fail']+=not previous and not info['strict']
                    full[mode][actor]&=bool(info['strict'])
        for mode in CONDITIONS:
            for actor in ACTORS:tasks[mode][actor]['all_queries_for_profile']+=full[mode][actor]
    ceilings.update(clean_minimal_reads=sum(lower),max_clean_minimal=max(lower),
                    profiles=len(group),reference_tape_preparation_calls=sum(lower))
    for mode in CONDITIONS:
        key='strict_clean_possible' if mode in ('clean','reordered') else (
            'strict_loss_forever_possible' if mode=='lost_forever' else 'strict_loss_once_possible')
        check(tasks[mode]['reference_rule']['strict']==ceilings[key],'rule/control ceiling')
        for actor in ACTORS:
            check(tasks[mode][actor]['strict']<=ceilings[key],'ceiling')
    return dict(limits=ceilings,teacher_forced=forcing,observed_coverage=coverage,closed=tasks,
                clean_by_filter=by_target,paired_against_clean=balanced)


def main():
    db=catalog()
    group=splits()
    uid={profile(key):key for key in db['users']}
    check(len(uid)==len(db['users']) and len(set(sum(group.values(),[])))==53,'identity partition')
    funcs=modules()
    models,training=freeze(group['train'],funcs,db,uid)
    pinned={name:v.info['head_sha256'] for name,v in models.items()}
    reports={k:evaluate(group[k],models,funcs,db,uid) for k in ('train','dev','test')}
    check(all(label==sha256(json.dumps([[k,models[name].weights[k]] for k in models[name].index],
                           separators=(',',':')).encode()).hexdigest() for name,label in pinned.items()),'fit drift')
    calls=sum(result['limits']['reference_tape_preparation_calls']+
              sum(r['calls'] for condition in result['closed'].values() for r in condition.values())
              for result in reports.values())+training['demo_training_tool_calls']
    inspect=dict(commit=REV,blobs=PINS,trajectories=TRAJECTORIES,
                 pins={k:sha256((D/k).read_bytes()).hexdigest() for k in
                       ('PROTOCOL.json','ABLATION.json','rank.py','retail_world.py','archive_train.py','closed_loop.py')})
    print(json.dumps(dict(inputs=inspect,training=training,reports=reports,actual_tool_calls=calls,
                          scope='projected simulated reads only, no network, no monetary or external effects'),
                     indent=2,sort_keys=True))


if __name__=='__main__':main()
