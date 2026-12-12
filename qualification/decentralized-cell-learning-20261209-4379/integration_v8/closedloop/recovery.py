"""Re-execute typed, scoped lookups. No unknown outcome is converted into a success."""
from rank import *
from closed_loop import freeze
from certification import score,bounds


def guarded(state,model):
    actions,features=describe(state)
    actual=model.scores(features)
    seen=Counter()
    counts=Counter(a.kind for a in actions)
    pending=set(a.kind for a in state.pending())
    flags=tuple(k in pending for k in ('user','order','product'))
    first={}
    for a in state.pending():first.setdefault(a.kind,a)
    for a,y in zip(actions,actual):
        manual=score(model.weights,a.kind,state.last,flags,state.seen(a),state.required(a),
                     first.get(a.kind)==a,counts[a.kind],seen[a.kind])
        check(y==manual,'integer formula')
        seen[a.kind]+=1
    return model.choose(state)


def one(mode,name,model,view,tools,kind,expected):
    state=State(kind)
    waiting=Counter()
    dropped=None
    calls=0
    losses=0
    defer=False
    returned=False
    while True:
        # Model gets no truth, table contents, loss schedule, or reference tape.
        a=guarded(state,model)
        if name=='reference_fit':
            check(a==reference(state),'strict dominance in replay')
        if a.kind=='finish':
            returned=True
            break
        if calls>=BUDGET:break
        raw=issue(tools,view,state,a)
        calls+=1
        if a.kind=='order' and dropped is None and mode!='clean':dropped=a
        if a==dropped and (mode=='lost_forever' or losses==0):
            losses+=1
            waiting[a]+=1
            raw=None
        state.take(a,raw)
        if waiting[a]>=2:
            defer=True
            break
    truth0,lower,n=expected
    exact=returned and state.answer()==truth0
    passed=bool(exact and state.complete())
    if passed:check(calls>=lower,'dependency lower bound')
    if defer:check(not passed and not returned,'deferred result')
    return Counter(tasks=1,calls=calls,losses=losses,deferred=int(defer),success=int(passed),
                   answered=int(returned),exact=int(exact),early_return=int(returned and not state.complete()),
                   insufficient_budget=int(not returned and not defer))


def run():
    tools=modules()
    db=catalog()
    users={profile(u):u for u in db['users']}
    sets=splits()
    fixed=json.loads((D/'REPORT.json').read_bytes())
    certificates=json.loads((D/'CHECK.json').read_bytes())
    models,_=freeze(sets['train'],tools,db,users)
    for name,m in models.items():
        check(m.info['head_sha256']==fixed['training']['models'][name]['head_sha256'],'rank pin')
        check(bounds(m)==certificates[name]['records'],'certificate changed')
    records={}
    for scope in ('dev','test'):
        stats={mode:{key:{level:Counter() for level in ('zero','catalog')}
                     for key in models} for mode in ('clean','lost_once','lost_forever')}
        for p in sets[scope]:
            for target in FILTERS:
                expected=truth(db,users[p],target)
                for mode,actors in stats.items():
                    for name,bins in actors.items():
                        view=project(db,users[p],False)
                        label='catalog' if expected[0].line_count>0 else 'zero'
                        val=one(mode,name,models[name],view,tools,target,expected)
                        bins[label].update(val)
        for mode,actors in stats.items():
            for name,bins in actors.items():
                base=fixed['reports'][scope]['closed'][mode][name]
                allcases=sum(bins.values(),Counter())
                check(allcases['tasks']==base['episodes'] and allcases['success']==base['strict'],
                      'controlled completion comparison')
                if mode!='lost_forever':
                    check(allcases['calls']==base['calls'] and allcases['deferred']==0,'untouched')
                else:
                    check(allcases['calls']<=base['calls'],'call reduction')
        records[scope]=stats
    print(json.dumps(dict(records=records,replay_policy='explicit deferral on the second missing result',
                           reference_sha256=sha256((D/'REPORT.json').read_bytes()).hexdigest(),
                           certification_sha256=sha256((D/'CHECK.json').read_bytes()).hexdigest()),
                     indent=2,sort_keys=True))


if __name__=='__main__':run()
