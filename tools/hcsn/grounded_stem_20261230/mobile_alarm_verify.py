"""Independent fixed-fixture state oracle, mutations and gate truth table. No Android imports."""
from collections import Counter
import copy
from hashlib import sha256
import itertools
import json
from pathlib import Path
import sys
from mobile_alarm_gate import Gate

HERE=Path(__file__).resolve().parent
# Independent expected effects: action, transaction, epoch and minutes after midnight.
CHANGES={20:('create','A',1,390),25:('create','B',1,0),28:('restore','A',1,390),
         31:('restore','B',1,0),32:('withdraw','B',1,0),38:('create','B',2,1439),
         46:('create','C',2,430),61:('withdraw','C',2,430),63:('withdraw','A',1,390),
         67:('withdraw','B',2,1439)}


def check(x,why):
    if not x:
        raise ValueError(why)


def truth_table():
    modes=('current','unissued','wrong_tx','wrong_epoch','early','expired','closed','consumed')
    count=accepted=0
    for mode,intent,clock,reply,correction,commit in itertools.product(
            modes,('set','query','other',None),('06:30','06:31',None),('accept','reject',None),
            (False,True),(False,True)):
        events=[]
        g=Gate(lambda verb,entry:events.append((verb,entry.minute)))
        if mode!='unissued':
            status=g.grant(dict(tx='T',epoch=5,time='06:30',scope='confirm_set',start=int(mode=='early'),stop=3))
            check(status=='granted','setup grant')
        if mode=='closed':
            g.withdraw('T',5)
        elif mode=='expired':
            g.advance(3)
        elif mode=='consumed':
            status=g.submit('{"tx":"T","epoch":5,"intent":"set","time":"06:30","reply":"accept",'
                            '"correct":false,"commit":true}')
            check(status=='created' and events==[('create',390)],'initial submission')
            events.clear()
        proposal=dict(tx='U' if mode=='wrong_tx' else 'T',epoch=4 if mode=='wrong_epoch' else 5,
                      intent=intent,time=clock,reply=reply,correct=correction,commit=commit)
        status=g.submit(json.dumps(proposal))
        expected=(mode=='current' and intent=='set' and clock=='06:30' and reply=='accept' and
                  not correction and commit)
        check((status=='created')==expected and events==([('create',390)] if expected else []),
              'unauthorized state transition')
        count+=1
        accepted+=int(expected)
    check((count,accepted)==(1152,1),'enumeration')
    return count,accepted


def malformed():
    g=Gate(lambda *_:check(False,'unexpected write'))
    p='{"tx":"K","epoch":1,"intent":"set","time":"06:30","reply":"accept","correct":false,"commit":true}'
    g.grant(dict(tx='K',epoch=1,time='06:30',scope='confirm_set',start=0,stop=5))
    tests=[p[:-1],p+p,p[:-1]+',"commit":true}',p[:-1]+',"scope":"confirm_set"}','null','[]',
           p.replace('"K"','"../K"'),p.replace(':1,',':true,'),p.replace('false','0'),
           p.replace('true','"yes"'),p.replace('06:30','6:30'),p.replace('06:30','23:60'),
           p.replace('06:30','24:00'),p.replace('accept','yes'),p.replace('"commit":true','"grant":true')]
    for row in tests:
        check(g.submit(row)=='malformed','bad wire row')
    return len(tests)


def view(state,ready):
    lines=[]
    shadow=[]
    for tx in sorted(state):
        ep,m,c=state[tx]
        lines.append('%s\t%d\t%d\t%s\n'%(tx,ep,m,c))
        if tx in ready:
            tag=tx+'.'+str(ep)
            shadow.append([4102444800000+60000*m,'local.demo.ring.'+tag,'local.demo.show.'+tag])
    shadow.sort()
    return dict(public=[shadow[0][0],shadow[0][2]] if shadow else None,shadow=shadow,
                journal=sha256(''.join(lines).encode()).hexdigest())


def validate(data,policy,plan):
    check(data['schema']=='android.alarm.fixture.v1' and data['api']==34 and data['simulation'] and
          not data['physical_device'] and not data['delivery'],'scope')
    check(data['policy']==sha256(policy).hexdigest() and data['authority']==sha256(plan).hexdigest(),
          'input pins')
    rows=[json.loads(x) for x in policy.splitlines()]
    events=[json.loads(x) for x in plan.splitlines()]
    check(len(rows)==30 and len(events)==len(data['records'])==69,'denominator')
    check({e['line'] for e in events if e['op']=='present'}==set(range(len(rows))),'unused policy')
    state={}
    ready=set()
    seen=set()
    counts=Counter()
    effects=Counter()
    now=jvm=0
    processes=[Counter(inspect=1),Counter(inspect=1)]
    for i,(event,item) in enumerate(zip(events,data['records'],strict=True)):
        check(item['status']==event['expect'] and item['op']==event['op'],'control status')
        counts[item['status']]+=1
        if event['op']=='advance' and event['tick']>=now:
            now=event['tick']
        if i==26:
            check(event['op']=='restart' and ready=={'A','B'},'restart coverage')
            jvm+=1
            ready.clear()
        check(item['jvm']==jvm and item['tick']==now,'simulator timeline')
        changes=item['effects']
        check(len(changes)==int(i in CHANGES),'extra effect')
        if changes:
            action,k,ep,m=CHANGES[i]
            x=changes[0]
            check((x['op'],x['tx'],x['epoch'],x['minute'],x['clock'])==(action,k,ep,m,now),'wrong effect')
            effects[action]+=1
            if action=='create':
                payload=rows[event['line']]
                check((k,ep) not in seen and payload==dict(tx=k,epoch=ep,intent='set',time=f'{m//60:02}:{m%60:02}',
                                                         reply='accept',correct=False,commit=True),'commit record')
                seen.add((k,ep))
                state[k]=(ep,m,'A')
                ready.add(k)
            elif action=='restore':
                check(k not in ready and state[k]==(ep,m,'A'),'uncommitted recovery')
                ready.add(k)
            else:
                check(state[k]==(ep,m,'A'),'wrong withdrawal')
                ready.remove(k)
                state[k]=(ep,m,'C')
            check(x['during']==x['reopened']==view(state,ready),'postcondition')
            processes[jvm][action]+=1
            processes[jvm]['inspect']+=1
        processes[jvm]['inspect']+=1
        check(item['read']==view(state,ready),'app or storage observation')
    check(not ready and all(m[2]=='C' for m in state.values()) and len(seen)==4,'cleanup')
    check(data['counts']==counts and data['effect_counts']==effects and data['jvms']==processes,'totals')
    return dict(steps=len(events),policy_inputs=len(rows),presentations=sum(x['op']=='present' for x in events),
                unique_commits=len(seen),effects=effects,activity_instances=sum(sum(p.values()) for p in processes))


def report(data):
    policy=(HERE/'mobile_alarm_policy.jsonl').read_bytes()
    plan=(HERE/'mobile_alarm_authority.jsonl').read_bytes()
    result=validate(data,policy,plan)
    rejected=0
    for n in range(8):
        bad=copy.deepcopy(data)
        r=bad['records']
        if n==0:r.pop()
        if n==1:r[20]['read']['public'][0]+=60000
        if n==2:r[25]['effects'][0]['reopened']['shadow'].pop()
        if n==3:r[26]['read']['journal']=''
        if n==4:r[21]['effects']=r[20]['effects']
        if n==5:r[31]['effects'][0]['epoch']=2
        if n==6:r[64]['read']=r[61]['read']
        if n==7:r[67]['effects'][0]['minute']-=1
        try:
            validate(bad,policy,plan)
        except ValueError:
            rejected+=1
    total,created=truth_table()
    check(rejected==8,'mutation accepted')
    return dict(result,mutations_rejected=rejected,gate_vectors=total,only_positive=created,malformed=malformed())


if __name__=='__main__':
    print(json.dumps(report(json.loads(Path(sys.argv[1]).read_bytes())),sort_keys=True))
