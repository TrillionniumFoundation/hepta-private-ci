"""Pure synthetic graphs. No dataset, paths, external services, models or user traces."""
from pathlib import Path
import sys,json
from itertools import product
from collections import Counter,defaultdict
from random import Random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fact_repair import Paths,check,Q,LIMIT,decode_page
from fact_branch import Branch,classify

def walk(d,q):
    x,rs=q
    tr=[]
    for p in rs:
        y=d.get((p,x))
        tr.append((p,x,y))
        if y is None:break
        x=y
    return tuple(tr)

def diff(a,b):
    return {k:b.get(k) for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}

def fn(a):
    return lambda p,x:a.get((p,x))

def flat(b,keys):
    return {k:b.read(*k) for k in keys}

def shown(t):
    return {e[:2] for e in t}

def check_cache(index,d):
    expected=defaultdict(lambda:defaultdict(list))
    for i,q in index.queries.items():
        tr=walk(d,q)
        check(tr==index.trace(i),'ordered trace')
        check(index.answer(i)==(tr[-1][-1] if tr else q[0]),'answer')
        for j,(p,x,y) in enumerate(tr):
            expected[p,x][i].append(j)
            check((p,x) in index.known and index.known[p,x]==y,'stale memo')
    check(len(expected)==len(index.watch) and set(expected)==set(index.watch),'index keys')
    for k in expected:
        check({i:tuple(v) for i,v in expected[k].items()}==dict(index.watch[k]),'postings')
    check(all(d.get(k)==v for k,v in index.known.items()),'all known')
    check(len(index.known)==len(set(index.known)),'memo length')

def replay(queries,parent,old,new,verify=False,page=None,reader=None):
    before=dict(parent.traces)
    delta=diff(old,new)
    seen=[]
    def call(p,x):
        seen.append((p,x))
        return (new.get((p,x)) if reader is None else reader(p,x))
    def whole(p,b):
        seen.append((p,b))
        return page(p,b)
    changed,log=parent.repair(delta,call,verify,read_page=whole if page else None)
    exact={i:walk(new,q) for i,q in queries.items()}
    impact={i for i in queries if before[i]!=exact[i]}
    check(impact==set(parent.touched(delta)) and log['affected']==len(impact),'invalidation')
    valid=set(parent.known)-delta.keys() if verify else set(parent.known)|delta.keys()
    necessary=set().union(*(shown(t) for t in exact.values()))-valid
    expected={(p,x//10) for p,x in necessary} if page else necessary
    check(len(seen)==len(expected)==log['reader_calls'] and set(seen)==expected,'exact read set')
    check(len(necessary)==log['uncached_keys_required'],'unique keys')
    count=sum(j>=len(before[i]) or before[i][j]!=e for i,t in exact.items() for j,e in enumerate(t))
    check(count==log['semantic_positions_written'],'minimal changed positions')
    check(sum(parent.answer(i)!=changed.answer(i) for i in queries)==log['answer_changes'],'outputs')
    for i,t in exact.items():
        for j in range(min(len(t),len(before[i]))):
            if before[i][j]==t[j]:
                check(before[i][j] is changed.traces[i][j],'reused interior')
        if i not in impact:check(parent.trace(i) is changed.trace(i),'shared tuple')
    check(dict(parent.traces)==before,'parent mutated')
    check_cache(changed,new)
    return changed,log,necessary

def exhaust():
    keys=list(product('pq',range(2)))
    graphs=[dict(zip(keys,z)) for z in product((None,0,1),repeat=4)]
    words=[(s,w) for s in (0,1) for j in range(4) for w in product('pq',repeat=j)]
    banks=[dict(enumerate(words)),{0:(0,('p','q','p'))},
           {0:(1,('q','p','q')),1:(1,('q','q')),2:(0,())}]
    tally=Counter()
    for old in graphs:
        for q in banks:
            parent=Paths.capture(q,fn(old))
            check_cache(parent,old)
            for new in graphs:
                delta=diff(old,new)
                for audit in (False,True):
                    child,log,required=replay(q,parent,old,new,audit)
                    tally['audited_transitions' if audit else 'trusted_transitions']+=1
                    tally['changed_positions']+=log['semantic_positions_written']
                    tally['cached_positions']+=log['copied_positions']
                    tally['queries']+=len(q)
                    tally['unknown_reads']+=len(required)
                    tally['same_answer_changed_proof']+=log['affected']-log['answer_changes']
                    if not audit:
                        for k in required:
                            # Two compatible worlds with the same parent cache and same delta.
                            check(k not in delta and k not in parent.known,'unknown key')
                            alt=0 if new[k] is None else None
                            prev=dict(old);post=dict(new)
                            prev[k]=post[k]=alt
                            check(diff(prev,post)==delta and all(walk(prev,t)==parent.trace(i)
                                  for i,t in q.items()),'counterfactual history')
                            check(any(walk(post,t)!=child.trace(i) for i,t in q.items()),'essential')
                            tally['two_world_witnesses']+=1
    return dict(tally,worlds=len(graphs),ordered_pairs=len(graphs)**2,packs=len(banks))

def fan(count=64,width=12):
    out={}
    for shared,warm in ((False,False),(True,False),(False,True)):
        old={('gate',0):1};qs={}
        for i in range(count):
            group=0 if shared else i
            rest=tuple((group+1)*1000+j for j in range(width-1))
            qs[i]=(0,('gate',)+rest)
            if warm:qs[i+count]=(2,rest)
            for start in (1,2):
                x=start
                for j,p in enumerate(rest):
                    y=1000000*start+group*1000+j
                    old[p,x]=y;x=y
        post=dict(old);post['gate',0]=2
        parent=Paths.capture(qs,fn(old))
        got={};label='warm' if warm else 'shared' if shared else 'independent'
        for audit in (False,True):
            _,stats,missing=replay(qs,parent,old,post,audit)
            expected=(0 if warm else (1 if shared else count)*(width-1))+int(audit)
            check(stats['reader_calls']==expected and stats['affected']==count,'fan-out')
            got['verify' if audit else 'trusted']=stats['reader_calls']
        out[label]=dict(got,paths_affected=count,positions=count*width)
    return out

def holes_and_support():
    x=LIMIT-1
    seed=[('a',0,1,'u'),('a',0,1,'u'),('a',0,1,'v'),('a',1,2,'k'),
          ('b',1,x,'z'),('b',0,0,'zero'),('b',2,x,'z2'),('a',x,0,'last')]
    a=Branch.seed(seed)
    for p,s,y,k in seed:check(a.formula(p,s)==y,'formula')
    check(a.formula('a',x-1) is None and a.formula('b',0)==0,'hole versus zero')
    check(a.cell(('a',0)).support==frozenset(('u','v')),'idempotent')
    q={'ab':(0,('a','b')),'ba':(0,('b','a')),'last':(x,('a',)),
       'zero':(0,('b',)*7),'missing':(5,('a','b')),'empty':(0,())}
    c=Paths.capture(q,a.formula)
    check(c.answer('ab')==x and c.answer('ba')==1 and c.answer('missing') is None,'order')
    b=a.edit([('remove','a',0,'u')])
    e=classify(c,a,b)
    check(not e['semantic'] and not e['no_old_witness'] and len(e['full_support'])==2,'support')
    b1=b.edit([('put','a',0,1,'new')])
    check(len(classify(c,b,b1)['no_old_witness'])==2 and not b.delta(b1)[0],'proof rotation')
    d=b.edit([('remove','a',0,'v')]);z=d.edit([('put','a',9,0,'near')])
    check(d.read('a',0) is None and z.read('a',0) is None and a.read('a',0)==1,'tombstone')
    m=d.edit([('put','a',0,2,'r'),('inherit','a',0)])
    check(m.read('a',0) is None,'nearest ancestor tombstone')
    sibling=a.edit([('put','a',0,2,'sibling'),('put','a',5,0,'newhole')])
    mixed=[a,b,b1,d,z,m,sibling,a]
    keys={('a',i) for i in (0,1,x,9,5)}|{('b',i) for i in (0,1,2,x)}
    stats=[]
    for old,new in zip(mixed,mixed[1:]):
        u,v=flat(old,keys),flat(new,keys)
        check(old.delta(new)[0]==diff(u,v),'symmetric ancestor delta')
        c,h,_=replay(q,c,u,v,False,reader=new.formula)
        stats.append([h['affected'],h['answer_changes'],h['reader_calls']])
    check(c.answer('ab')==x and c.answer('missing') is None,'rollback')
    return dict(ordered_results=[x,1],source_only_refreshes=len(e['full_support']),
                semantic_refreshes=len(e['semantic']),roundtrip=stats)

def batch():
    a=Branch.seed([('r',0,1,'a'),('s',1,3,'b'),('s',2,3,'c')])
    c=Paths.capture({0:(0,('r','s'))},a.formula)
    e1=('put','r',0,2,'new')
    e2=('put','r',0,1,'a')
    b=a.edit([e1]);d=b.edit([e2]);f=a.edit([e1,e2]);rev=a.edit([e2,e1])
    exact=[]
    now=c
    for u,v in [(a,b),(b,d)]:
        now,s=now.repair(u.delta(v)[0],v.formula)
        exact.append(s)
    _,z=c.repair(a.delta(f)[0],f.formula)
    check(a.delta(f)[0]=={} and f.read('r',0)==1 and rev.read('r',0)==2,'event order')
    check(sum(s['affected'] for s in exact)==2 and z['affected']==0,'coalescing')
    check(sum(s['answer_changes'] for s in exact)==0,'rejoin')
    return dict(sequential_invalidations=2,atomic_invalidations=0,answer_changes=0,
                first_last_writes=[rev.read('r',0),f.read('r',0)])

def islands(width=1000):
    old={(i,i):i+1 for i in range(width)}
    old[1,5000]=2;old[701,6000]=702
    new=dict(old);new[0,0]=5000;new[700,700]=6000
    q={0:(0,tuple(range(width)))}
    c=Paths.capture(q,fn(old))
    _,h,_=replay(q,c,old,new)
    check(h['semantic_positions_written']==4 and h['copied_positions']==width-4 and
          h['reader_calls']==2 and h['answer_changes']==0,'islands')
    return h

def pages():
    old={('r',k):k+100 for k in range(10)}
    old.update({('s',k):k+10 for k in range(10)})
    old.update({('s',k+100):k+1000 for k in range(10)})
    new=dict(old);new.update({('r',k):k for k in range(10)})
    branch=Branch.seed([(p,x,y,'source') for (p,x),y in new.items()])
    q={i:(i,('r','s')) for i in range(10)}
    c=Paths.capture(q,fn(old))
    out={}
    for audit in (False,True):
        _,h,_=replay(q,c,old,new,audit)
        _,f,_=replay(q,c,old,new,audit,page=branch.page)
        check(h['reader_calls']==10+10*int(audit) and f['reader_calls']==1+int(audit),'pages')
        out['verify' if audit else 'trusted']=[h['reader_calls'],f['reader_calls']]
    neighbor=dict(old);neighbor['s',105]=2
    q2={0:q[0]}
    b=Paths.capture(q2,fn(old))
    _,h,_=replay(q2,b,old,neighbor)
    check(h['affected']==0,'same-page neighbor')
    return out

def branch_random():
    r=Random(78613033)
    keys=list(product(('p','q','s'),range(8)))
    old={k:r.randrange(8) for k in keys if r.randrange(3)}
    a=Branch.seed([(p,x,y,'s')for (p,x),y in old.items()])
    q={i:(r.randrange(8),tuple(r.choice('pqs') for j in range(i%11))) for i in range(25)}
    ix=Paths.capture(q,a.formula);snapshots=[(a,ix,old)]
    counts=Counter()
    for t in range(240):
        if t%8==0:a,ix,old=r.choice(snapshots)
        events=[];new=dict(old)
        for _ in range(r.randrange(1,7)):
            p,x=r.choice(keys)
            if r.random()<0.25:
                events.append(('del',p,x));new.pop((p,x),None)
            else:
                y=r.randrange(8)
                events.append(('put',p,x,y,'r'+str(t)));new[p,x]=y
        b=a.edit(events)
        check(a.delta(b)[0]==diff(old,new),'delta')
        ch,stats,_=replay(q,ix,old,new,bool(t%2),b.page if t%3==0 else None,b.formula)
        for k in ('reader_calls','affected','answer_changes'):counts[k]+=stats[k]
        if t%11==0:ch=ch.compact()
        snapshots.append((b,ch,new));a,ix,old=b,ch,new
    for a,ix,old in snapshots:check_cache(ix,old)
    return dict(counts,descendants=240,all_ancestors_rechecked=len(snapshots))

def negatives():
    root=Branch.seed([('p',0,0,'s')]);q={0:(0,('p','q'))}
    c=Paths.capture(q,root.formula)
    conflict=0
    for test in (lambda:root.edit([('add','p',0,1,'t')]),
                 lambda:Branch.seed([('p',0,1,'s'),('p',0,2,'t')]),
                 lambda:root.edit([('put','p',0,1,'t'),('remove','p',0,'missing')]),
                 lambda:root.edit([('put','p',0,LIMIT,'t')]),
                 lambda:root.edit([('put','p',-1,1,'t')]),
                 lambda:root.delta(Branch.seed([])),
                 lambda:c.repair({('q',0):2},lambda p,x:3,verify=True),
                 lambda:decode_page('q',LIMIT//10,(1<<9,[0]*10,[0]*10)),
                 lambda:Paths.capture({0:(False,())},root.read)):
        try:test()
        except (TypeError,ValueError):conflict+=1
        else:raise AssertionError('rejection failed')
    check(root.read('p',0)==0 and c.answer(0) is None,'failure atomicity')
    changed=root.edit([('put','q',0,1,'u')])
    stale,h=c.repair({},changed.formula,verify=True)
    honest,_=c.repair(root.delta(changed)[0],changed.formula,verify=True)
    check(stale.answer(0) is None and honest.answer(0)==1,'omitted delta counterexample')
    return dict(denials=conflict,incomplete_delta_undetectable=True,
                stale_if_omitted=stale.answer(0),with_complete_delta=honest.answer(0))

def main():
    return dict(exhaustive=exhaust(),fan=fan(),support=holes_and_support(),batch=batch(),
                islands=islands(),pages=pages(),branches=branch_random(),negative=negatives(),
                external_examples=0,physical_hia_calls=0)
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
