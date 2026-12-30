"""Structural and transition checks. Only optional data source: the pinned 700 development rows."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from slot_memory import Memory, consume, route, remember
from slot_memory.memory import HISTORY, PLURAL
from slot_expansion import LABELS
from slot_expansion.develop import data, spans

PIN = '88bc9536b3799b71dec5e96c75707855834f86a0fd090b92b860fdf3c76df4c6'
USER = dict(role='operator',device='desk',session='one')
OTHER = dict(USER,session='two')
CHILD = dict(USER,device='phone')
THIRD = dict(USER,role='viewer')
M = 'PlayMusic'


def require(ok):
    if not ok:
        raise AssertionError('slot memory check failed')


def verify():
    lock = (HERE.parent/'slot_expansion/LOCK.json').read_bytes()
    require(sha256(lock).hexdigest()==PIN)
    for f,digest in json.loads(lock)['sources'].items():
        require(sha256((HERE.parent/f).read_bytes()).hexdigest()==digest)


def inert(r):
    require(r['authority']=='DENY_ALL' and r['executed'] is False)
    return r


class Pair:
    def __init__(self):
        self.pair = (Memory('weights'),Memory('dict'))
        self.calls = 0

    def send(self,who,op,q,rev,status,now=0,**fields):
        raw = dict(**who,op=op,request=q,rev=rev,**fields)
        a,b = [inert(m.apply(raw,now=now)) for m in self.pair]
        require(a==b and a['status']==status)
        self.calls+=1
        return a

    def audit(self):
        reports = [inert(m.audit()) for m in self.pair]
        require(all(r['retained_text_nodes']==0 for r in reports))
        require(reports[0]['historical_cells']==reports[1]['historical_cells'])
        return reports[0]['historical_cells']


def all_slots():
    c = Pair()
    c.send(USER,'open',1,0,'opened')
    expected = {}
    n = 0
    for i,(task,names) in enumerate(LABELS.items(),1):
        values = {k:[f'類{n+j}次{a}'+chr(0) for a in range(4 if (task,k) in PLURAL else 1)]
                  for j,k in enumerate(names)}
        n+=len(values)
        many = [k for k in values if len(values[k])==4]
        expected[task] = {k:v.copy() for k,v in values.items()}
        result = c.send(USER,'put',i+1,i,'stored',task=task,slots=values,plural=many,ttl=9)
        require(result['rev']==i+1)
        # No mutable reference to caller-supplied lists or dictionary may survive.
        for row in values.values():
            row.clear()
        values.clear()
        require(c.audit()>0)
    q = len(LABELS)+1
    for task,values in expected.items():
        for _ in range(2):
            q+=1
            response = c.send(USER,'recall',q,8,'recalled',task=task)
            require(response['slots']==values)
            for row in response['slots'].values():
                row.clear()
    before = c.audit()
    c.send(USER,'clear',q+1,8,'cleared')
    require(c.audit()==0)
    c.send(USER,'restore',q+2,9,'bad_source',source_rev=8)
    require(not c.send(USER,'recall',q+3,9,'recalled',task=M)['slots'])
    return dict(task_addresses=n,multi_addresses=len(PLURAL),
                occurrences=sum(len(v) for d in expected.values() for v in d.values()),
                aliasing_read_checks=14,before_clear_cells=before,after_clear_cells=c.audit())


def isolation():
    cases,observed = 0,0
    for seq in product(range(3),repeat=6):
        if any(seq.count(k)!=2 for k in range(3)):
            continue
        cases+=1
        c = Pair()
        c.send(USER,'open',1,0,'opened')
        c.send(USER,'put',2,1,'stored',task=M,slots=dict(track=['X','Y']),plural=['track'],ttl=9)
        # Same device/session but different role is not implicitly accessible.
        c.send(THIRD,'recall',1,1,'unknown_scope',task=M)
        c.send(THIRD,'open',1,0,'opened')
        require(c.send(THIRD,'recall',2,1,'recalled',task=M)['slots']=={})
        # Same role in a new session gets no values unless explicitly forked.
        c.send(OTHER,'open',1,0,'opened')
        require(c.send(OTHER,'recall',2,1,'recalled',task=M)['slots']=={})
        c.send(OTHER,'put',3,1,'stored',task=M,slots=dict(track=['Z']),plural=[],ttl=5)
        c.send(USER,'fork',3,2,'bad_child',child_role='viewer',child_device='desk',child_session='idle')
        c.send(USER,'fork',4,2,'forked',child_role=CHILD['role'],child_device=CHILD['device'],
               child_session=CHILD['session'])
        scopes = [USER,OTHER,CHILD]
        q,rev,step = [4,3,0],[2,2,1],[0,0,0]
        ref = [[['X','Y'],['A'],['X','Y']],[['Z'],[],[]],[['X','Y'],['P','Q'],['V']]]
        for k in seq:
            i = step[k]
            q[k]+=1
            if i==1 and k in (0,1):
                c.send(scopes[k],'restore',q[k],rev[k],'restored',source_rev=2)
            elif k==1:
                c.send(scopes[k],'withdraw',q[k],rev[k],'withdrawn',task=M,slot='track')
            else:
                val = ref[k][i+1]
                c.send(scopes[k],'replace',q[k],rev[k],'stored',task=M,expected=dict(track=ref[k][i]),
                       slots=dict(track=val),plural=['track'] if len(val)>1 else [],ttl=5)
            step[k]+=1
            rev[k]+=1
            for j,who in enumerate(scopes):
                q[j]+=1
                v = ref[j][step[j]]
                r = c.send(who,'recall',q[j],rev[j],'recalled',task=M)
                require(r['slots']==(dict(track=v) if v else {}))
                observed+=1
            require(c.audit()>0)
        # At tick 5 the older source snapshot is live while new child values expire.
        for j,who in enumerate(scopes):
            q[j]+=1
            r = c.send(who,'recall',q[j],rev[j],'recalled',now=5,task=M)
            require(r['slots']==(dict(track=['X','Y']) if j==0 else {}))
            observed+=1
        c.send(USER,'recall',q[0]+1,rev[0],'recalled',now=9,task=M)
        require(c.audit()==0)
    require(cases==90 and observed==1890)
    return dict(interleavings=cases,checks=observed,roles=2,active_mutation_scopes=3,
                all_histories_empty_at_deadline=True)


def atomic():
    c = Pair()
    c.send(USER,'open',1,0,'opened')
    c.send(USER,'put',2,1,'stored',task=M,slots=dict(track=['Base'],artist=['Group']),plural=[],ttl=8)
    q = 2
    probes = [
        ('put','conflict',dict(slots=dict(album=['New'],track=['Conflict']))),
        ('replace','conflict',dict(slots=dict(track=['A'],artist=['B']),expected=dict(track=['Base'],artist=['bad']))),
        ('put','ambiguous',dict(slots=dict(album=['A','B']))),
        ('put','ambiguous',dict(slots=dict(service=['A','B']),plural=['service'])),
        ('put','bad_values',dict(slots=dict(album=['x','x']),plural=['album'])),
        ('put','bad_values',dict(slots=dict(album=['x','y','z','a','b']),plural=['album'])),
        ('put','bad_values',dict(slots=dict(album=['猫'*33]))),
        ('put','bad_values',dict(slots=dict(album=['\ud800']))),
        ('put','bad_values',dict(slots=dict(album=['A'],unknown=['bad']))),
        ('put','bad_values',dict(slots=dict(album='x'))),
        ('put','bad_shape',dict(slots=dict(album=['x']),text='unretained marker')),
        ('put','bad_shape',dict(slots=dict(album=['x']),authority='invalid')),
        ('put','bad_ttl',dict(slots=dict(album=['A']),ttl=True)),
        ('replace','bad_expected',dict(slots=dict(artist=['A']),expected=dict(track=['Base']))),
    ]
    for op,status,fields in probes:
        q+=1
        c.send(USER,op,q,2,status,**dict(dict(task=M,plural=[],ttl=8),**fields))
        require(c.audit()==2)
        c.send(USER,'recall',q,2,'old_request',task=M)
        q+=1
        require(c.send(USER,'recall',q,2,'recalled',task=M)['slots']==dict(track=['Base'],artist=['Group']))
    c.send(USER,'recall',q+1,1,'stale_revision',task=M)
    c.send(USER,'withdraw',q+2,2,'withdrawn',task=M,slot='track')
    require(c.audit()==2)  # only the artist survives in two snapshots
    c.send(USER,'restore',q+3,3,'restored',source_rev=2)
    require(c.send(USER,'recall',q+4,4,'recalled',task=M)['slots']==dict(artist=['Group']))
    c.send(USER,'recall',q+5,4,'recalled',now=8,task=M)
    require(c.audit()==0)
    c.send(USER,'recall',q+6,4,'bad_clock',now=7,task=M)
    c.send(USER,'restore',q+7,4,'restored',now=8,source_rev=2)
    require(c.send(USER,'recall',q+8,5,'recalled',now=8,task=M)['slots']=={})
    for i in range(HISTORY):
        c.send(USER,'withdraw',q+9+i,5+i,'withdrawn',now=8,task=M,slot='track')
    c.send(USER,'restore',q+9+HISTORY,5+HISTORY,'bad_source',now=8,source_rev=5)
    require(c.audit()==0)
    return dict(batch_rejections=len(probes),duplicate_requests=len(probes),
                unchanged_batch_checks=len(probes),history_window=HISTORY,
                withdrawal_restore_blocked=True,expiry_restore_blocked=True,eviction_enforced=True)


def negative_audit():
    # The checker must actually reject text, bytes and non-built-in containers.
    bad = ['marker',b'marker',bytearray(b'marker'),['marker'],{'marker':0},((b'marker',),)]
    for v in bad:
        m = Memory()
        m._scopes[0] = v
        try:
            m.audit()
        except ValueError:
            continue
        raise AssertionError('audit accepted non-integer state')
    return len(bad)


def api():
    class Fixture:
        def read(self,text):
            return [-1,3],0
    text = 'Play “Dawn” and “Sunset”.'
    full = inert(route(Fixture(),text))
    require(full['slots']=={'track':['Dawn','Sunset']} and full['status']=='draft')
    require(inert(route(Fixture(),text,'base'))['status']=='unresolved_intent')
    for command in ('Play “Dawn” or “Sunset”.','Play “Dawn” and “Dawn”.','Play “A” “B” “C” “D” “E”.'):
        out = inert(consume(M,command))
        require(out['status']=='review' and not out['slots'] and not out['spans'])
    result = inert(remember(M,{'artist':['Demo'],'track':['One','Two']},plural=['track']))
    require(result['status']=='roundtrip')
    return dict(stub_read_interface=True,actual_router_measured=False,refusals=3,
                multiple_readback=True,clear_expiry_and_restore=True)


def review_development(folder):
    totals = Counter()
    for task,text,gold in data(folder):
        r = inert(consume(task,text))
        require(r==consume(task,text,'dict'))
        pred = spans(r)
        totals.update(n=1,draft=int(r['status']=='draft'),review=int(r['status']=='review'),
                      exact=int(r['status']=='draft' and pred==gold),
                      matched=len(pred&gold),gold=len(gold),predicted=len(pred))
    totals['f1'] = 2*totals['matched']/(totals['gold']+totals['predicted'])
    return dict(supplied_task=True,development_only=True,**totals)


def run(folder=None):
    verify()
    output = dict(lock_sha256=PIN,authority='DENY_ALL',executed=False,
                  source_sha256={f:sha256((HERE/f).read_bytes()).hexdigest() for f in ('memory.py','__init__.py','check.py')},
                  all_slots=all_slots(),atomic=atomic(),interleavings=isolation(),
                  non_numeric_states_rejected=negative_audit(),api=api())
    if folder is not None:
        output['development']=review_development(folder)
    verify()
    return output


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,indent=2,allow_nan=False))
