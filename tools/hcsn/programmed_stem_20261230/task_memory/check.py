"""Independent small-state oracles, complete ordered interleavings, and replay."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from task_memory.memory import (Memory, Sparse, Q, WIDTH, TASKS, SLOTS, ADDRESSES, COLUMN,
                                MAX_REVISIONS, MAX_BRANCHES, MAX_COUNTER)
from task_memory.replay import replay

TITLE = dict(task='PlayMusic',slot='title')
ROOT = ('desk','alpha')
SCOPES = (ROOT,('phone','alpha'),('desk','beta'))


def check(ok):
    if not ok:
        raise AssertionError('slot-memory evidence mismatch')


def packet(op,request,rev,scope=ROOT,**fields):
    return dict(device=scope[0],session=scope[1],request=request,rev=rev,op=op,**fields)


def inert(result):
    check(result.get('authority')=='DENY_ALL' and result.get('executed') is False)
    return {k:v for k,v in result.items() if k not in ('authority','executed')}


def run_both():
    left,right = Memory(),Memory('dict')
    def dispatch(event,now=0):
        a,b = [m.apply(event,now=now) for m in (left,right)]
        check(a==b)
        return inert(a)
    return dispatch


def trace():
    raw = (HERE/'EVENTS.jsonl').read_bytes().splitlines(keepends=True)
    expected = (HERE/'LOG.jsonl').read_bytes()
    results = list(replay(raw))
    check(results==list(replay(raw,'dict')))
    check(''.join(results).encode('ascii')==expected)
    parsed = [json.loads(line) for line in results]
    rows = {r['line']:inert(r) for r in parsed}
    for i,status in {20:'conflict',21:'conflict',22:'forked',23:'forked',24:'exists',
                     26:'old_request',27:'stale_revision',34:'missing',40:'missing',
                     44:'missing',49:'missing',52:'bad_shape',53:'old_request',
                     54:'bad_slot',55:'bad_task',56:'unknown_scope',57:'bad_clock',
                     58:'missing'}.items():
        check(rows[i]['status']==status)
    for i,value in {28:'Square_0',29:'月面 α',31:'月面 α',35:'Square_0',37:'月面 α',
                    41:'Book_0',42:'Child_0',43:'T+8',51:'Wave_0'}.items():
        check(rows[i]['value']==value)
    check(rows[37]['expires']==51 and rows[46]['slots']=={'location':'Zone_G'})
    check(rows[47]['slots']=={'location':'Zone_B','time':'T+20'})
    check(rows[48]['slots']==rows[59]['slots']=={})
    # A byte-level variation preserving the parsed value must still change the chain.
    other = raw.copy()
    other[9] = b' '+other[9]
    changed = list(replay(other))
    check(results[:9]==changed[:9] and all(a!=b for a,b in zip(results[9:],changed[9:])))
    return dict(count=len(rows),terminal_chain=parsed[-1]['chain'],
                statuses=dict(Counter(r['status'] for r in parsed)),byte_variation_detected=True)


def locality():
    check(len(set(ADDRESSES))==len(COLUMN)==31)
    send = run_both()
    send(packet('open',1,0))
    request,rev,values = 1,1,{}
    for i,(task,slot) in enumerate(ADDRESSES):
        value = f'Ω{i}'+chr(0)+('猫' if i%2 else 'e\u0301')
        payload = Sparse.encode(value)
        check(Sparse.decode(payload)==value and len(payload)==WIDTH+1)
        check(all(0<=a*Q<1<<56 for a in payload))
        request+=1
        reply = send(packet('put',request,rev,task=task,slot=slot,value=value,ttl=100))
        rev+=1
        check(reply==dict(status='stored',rev=rev,expires=100))
        values[(task,slot)] = value
        for pair in ADDRESSES:
            request+=1
            result = send(packet('read',request,rev,task=pair[0],slot=pair[1]))
            desired = (dict(status='found',rev=rev,value=values[pair],expires=100)
                       if pair in values else dict(status='missing',rev=rev))
            check(result==desired)
    for task in TASKS:
        request+=1
        check(send(packet('recall',request,rev,task=task))==
              dict(status='recalled',rev=rev,slots={k:values[(task,k)] for k in SLOTS[task]}))
    # Dense, integer arithmetic reference independent of the column lookup.
    matrix = [Sparse.encode(values[pair]) for pair in ADDRESSES]
    for j,pair in enumerate(ADDRESSES):
        q = [int(i==j)*Q for i in range(len(ADDRESSES))]
        expected = tuple(sum(w*t for w,t in zip(row,q))//Q for row in zip(*matrix))
        check(expected==matrix[COLUMN[pair]] and Sparse.decode(expected)==values[pair])
    return dict(columns=len(ADDRESSES),all_pair_reads=len(ADDRESSES)**2,
                complete_task_reads=len(TASKS),dense_reference_queries=len(matrix),
                q24_components_per_occupied_column=WIDTH+1,max_unsigned_product=255*Q*Q)


def short_sequences():
    # One-address reference uses raw strings and expiry times; withdrawal
    # physically purges ALL historical entries. The implementation uses barriers.
    actions = ('insert_A','insert_B','replace_A','withdraw','restore_2','advance')
    paths,steps = 0,0
    outcomes = Counter()
    for seq in product(actions,repeat=5):
        paths+=1
        send = run_both()
        check(send(packet('open',1,0))==dict(status='opened',rev=1))
        history = [None]
        now,q = 0,1
        def visible(entry):
            return entry if entry is not None and now<entry[1] else None
        def reading():
            current = visible(history[-1])
            return (dict(status='missing',rev=len(history)) if current is None
                    else dict(status='found',rev=len(history),value=current[0],expires=current[1]))
        for action in seq:
            steps+=1
            current = visible(history[-1])
            rev = len(history)
            q+=1
            if action=='advance':
                now+=1
                event = packet('read',q,rev,**TITLE)
                expected = reading()
            elif action=='withdraw':
                event = packet('withdraw',q,rev,**TITLE)
                history = [None]*(rev+1)
                expected = dict(status='withdrawn',rev=rev+1)
            elif action=='restore_2':
                event = packet('restore',q,rev,source_rev=2)
                if rev>2:
                    history.append(visible(history[1]))
                    expected = dict(status='restored',rev=rev+1)
                else:
                    expected = dict(status='bad_source')
            else:
                replace = action=='replace_A'
                word,ttl = {'insert_A':('A',2),'insert_B':('β',3),'replace_A':('猫',1)}[action]
                event = packet('replace' if replace else 'put',q,rev,**TITLE,value=word,ttl=ttl)
                if replace:
                    event['expected'] = 'A'
                valid = (current is not None and current[0]=='A') if replace else current is None
                if valid:
                    history.append((word,now+ttl))
                    expected = dict(status='stored',rev=rev+1,expires=now+ttl)
                else:
                    expected = dict(status='conflict')
            check(send(event,now)==expected)
            outcomes[expected['status']]+=1
            q+=1
            check(send(packet('read',q,len(history),**TITLE),now)==reading())
    check(paths==7776 and steps==38880)
    return dict(alphabet=actions,depth=5,paths=paths,transitions=steps,
                post_transition_read_checks=steps,reference='plain strings; purge history on withdrawal',
                statuses=dict(outcomes))


def isolation():
    # All 6!/(2!)^3 interleavings of three local two-write scripts.
    paths,reads = 0,0
    for sequence in product(range(3),repeat=6):
        if any(sequence.count(k)!=2 for k in range(3)):
            continue
        paths+=1
        send = run_both()
        send(packet('open',1,0))
        send(packet('put',2,1,**TITLE,value='X',ttl=10))
        for i,scope in enumerate(SCOPES[1:],3):
            check(send(packet('fork',i,2,child_device=scope[0],child_session=scope[1]))==
                  dict(status='forked',rev=2,child_rev=1))
        q,rev,stage = [4,0,0],[2,1,1],[0,0,0]
        local = [[('X',10),('A',5),('X',10)],
                 [('X',10),None,None],[('X',10),('B',5),('C',5)]]
        for k in sequence:
            q[k]+=1
            scope = SCOPES[k]
            step = stage[k]
            if step==1 and k!=2:
                event = packet('restore',q[k],rev[k],scope,source_rev=2 if k==0 else 1)
                status = 'restored'
            elif k==1:
                event = packet('withdraw',q[k],rev[k],scope,**TITLE)
                status = 'withdrawn'
            else:
                event = packet('replace',q[k],rev[k],scope,**TITLE,
                               expected=local[k][step][0],value=local[k][step+1][0],ttl=5)
                status = 'stored'
            rev[k]+=1
            stage[k]+=1
            result = send(event)
            check(result['status']==status and result['rev']==rev[k])
            for j,other in enumerate(SCOPES):
                q[j]+=1
                x = local[j][stage[j]]
                desired = (dict(status='found',rev=rev[j],value=x[0],expires=x[1])
                           if x else dict(status='missing',rev=rev[j]))
                check(send(packet('read',q[j],rev[j],other,**TITLE))==desired)
                reads+=1
        for j,scope in enumerate(SCOPES):
            check(send(packet('read',q[j]+1,rev[j],scope,**TITLE),10)==
                  dict(status='missing',rev=rev[j]))
            reads+=1
    check(paths==90 and reads==1890)
    return dict(scope_count=3,order_preserving_interleavings=paths,reads=reads)


def boundaries():
    rejected = Counter()
    def deny(actual,reason):
        check(actual==dict(status=reason))
        rejected[reason]+=1
    send = run_both()
    check(send(packet('open',1,0))['status']=='opened')
    q = 1
    def reject(changes,reason,now=0):
        nonlocal q
        q+=1
        deny(send({**packet('put',q,1,**TITLE,value='Z',ttl=1),**changes},now),reason)
    for k,x in [('device','手'),('session',''),('device','a'*25),('session','a.b'),
                ('rev',True),('request',False),('request',0),('request',1.0)]:
        reject({k:x},'bad_header')
    for x in [None,0,True,'',[],{},'a'*97,'猫'*33,'\ud800']:
        reject({'value':x},'bad_value')
    for x in [True,0,-1,1.0,86401]:
        reject({'ttl':x},'bad_value')
    for x in ['Title','title ','ｔitle',None,[],0]:
        reject({'slot':x},'bad_slot')
    for x in ['playMusic','PlayMusic ','ＰlayMusic',None,{},0]:
        reject({'task':x},'bad_task')
    for change in [{'authority':'anything'},{'op':'execute'},{'op':[]},{'extra':0}]:
        reject(change,'bad_shape')
    reject({'rev':3},'stale_revision')
    deny(send(packet('put',q,1,**TITLE,value='Z',ttl=1)),'old_request')
    for t in (False,-1,MAX_COUNTER+1,0.0):
        reject({},'bad_clock',t)
    for value in ('猫'*32,chr(0)*96,'é','e\u0301'):
        check(Sparse.decode(Sparse.encode(value))==value)
    q+=1
    check(send(packet('put',q,1,**TITLE,value='猫'*32,ttl=86400))['status']=='stored')
    deny(send(packet('restore',q+1,2,source_rev=True)),'bad_source')
    deny(send(packet('replace',q+2,2,**TITLE,value='a',ttl=1,expected=0)),'bad_expected')
    deny(send(packet('fork',q+3,2,child_session='a',child_device='手')),'bad_child')
    deny(send(packet('put',q+4,2,**TITLE,value='a',ttl=1),MAX_COUNTER),'bad_expiry')
    for line in (b'{}',b'{"now":1,"now":2,"event":{}}',b'{"now":NaN,"event":{}}',
                 b'{"now":1,"event":{"x":1,"x":2}}',b'\xff','{}'.encode('utf-16')):
        check(inert(json.loads(next(replay([line]))))['status']=='bad_json')
        rejected['bad_json']+=1
    send = run_both()
    for i in range(MAX_BRANCHES):
        check(send(packet('open',1,0,('device',f's{i}')))['status']=='opened')
    deny(send(packet('open',1,0)),'branch_limit')
    send = run_both()
    send(packet('open',1,0))
    for rev in range(1,MAX_REVISIONS):
        check(send(packet('withdraw',rev+1,rev,**TITLE))==dict(status='withdrawn',rev=rev+1))
    deny(send(packet('restore',MAX_REVISIONS+1,MAX_REVISIONS,source_rev=1)),'revision_limit')
    return dict(rejected=sum(rejected.values()),reasons=dict(rejected))


def run():
    names = ('__init__.py','memory.py','replay.py','check.py','EVENTS.jsonl','LOG.jsonl')
    return dict(authority='DENY_ALL',executed=False,offline=True,synthetic_inputs=True,
                task_names=TASKS,shared_policy_backends=['weights','dict'],
                source_sha256={f:sha256((HERE/f).read_bytes()).hexdigest() for f in names},
                replay=trace(),locality=locality(),small_model=short_sequences(),
                isolation=isolation(),boundaries=boundaries(),neural_advantage_established=False)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
