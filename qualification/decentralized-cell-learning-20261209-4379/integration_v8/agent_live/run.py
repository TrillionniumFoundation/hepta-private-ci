"""Offline integration, real SDK approval pause and real local callback execution."""
import asyncio,json,tempfile,sys,statistics
from collections import Counter
from pathlib import Path
from time import perf_counter_ns
from engine import Session,Case,Permission,Tracker,NETWORK,verify_source
from learning import D,PROBE,ROSTER,EPOCH,Store,Edited,Inadmissible,need,exact
FIRST=[Case(i+1,'A' if n<6 else 'B',n) for i,n in enumerate((2,3,5,6,8,9))]
SECOND=[Case(7,'F',8,'reverse'),Case(8,'B',9,'partial'),Case(9,'F',2,'wrong'),
        Case(10,'F',3,'reject'),Case(11,'X',5,'withdraw_pending'),Case(12,'Y',6,'withdraw_in_flight'),
        Case(13,'F',5,'wrong_tool')]

def reject(fn):
    try:fn()
    except Inadmissible:return True
    raise AssertionError('unexpectedly accepted')

def untouched(path,tracker):
    buf=path.read_bytes()
    probes=[tracker.marker,tracker.alias,tracker.reply_marker]
    need(all(v.encode() not in buf for v in probes),'raw canary in persistent facts')
    return True

def summarize(sessions):
    c=Counter()
    for s in sessions:c.update(s.h.events)
    return dict(c)

def take(store,sessions):
    ids={s.h.pid for s in sessions}
    rows=[r for r in store.current().rows if r.provider_attempt in ids]
    return dict(visible=len(rows),verified=sum(r.verified for r in rows),
                approved=sum(s.h.events['approved'] for s in sessions),
                starts=sum(s.h.events['tool_start'] for s in sessions),
                ends=sum(s.h.events['tool_end'] for s in sessions))

# Synthetic explicit choices. Missing scopes default to no collection.
OPT_INS={'A':True,'B':True,'F':True,'X':True,'Y':True,'none':False}
class Activity:
    def __init__(self,path):
        self.path=path
        self.tracker=Tracker()
        self.store=Store(path,EPOCH)
        self.cell=Edited()
        self.cell.synchronize(self.store)
        self.perms={}
        self.stats=Counter()
        self.update_times=[]
    def permit(self,key):
        if key not in self.perms:
            p=Permission('grant-'+key,'typed-integer-demo',OPT_INS.get(key,False))
            p.register(self.store)
            self.perms[key]=p
        return self.perms[key]
    def refresh(self):
        t=perf_counter_ns()
        self.cell.synchronize(self.store)
        self.update_times.append(perf_counter_ns()-t)
    async def batch(self,cases):
        sessions=[Session(self.store,c,self.permit(c.group),self.tracker) for c in cases]
        await asyncio.gather(*(s.pause() for s in sessions))
        pending=take(self.store,sessions)
        need(not pending['starts'] and not pending['verified'],'pending credit')
        for s in sessions:s.decide()
        approved=take(self.store,sessions)
        need(not approved['starts'] and not approved['verified'],'approval credit')
        await asyncio.gather(*(s.resume() for s in sessions))
        complete=take(self.store,sessions)
        need(not complete['verified'],'unsealed credit')
        sealed=[]
        for s in sessions:
            s.h.seal()
            self.refresh()
            rows=[r for r in self.cell.cut.rows if r.provider_attempt==s.h.pid]
            credited=[r.ordinal for r in rows if r.verified]
            expected=([] if not s.grant.accept else {'ordinary':[0],'partial':[1]}.get(s.case.mode,[]))
            need(credited==expected,'incorrect credit')
            need(len({r.raw_call_id for r in rows})==len(rows),'aliased callback')
            sealed.append(dict(mode=s.case.mode,verified_ordinals=credited,
                               proposed=len(rows),head_support=self.cell.n))
        counters=summarize(sessions)
        self.stats.update(counters)
        flags=Counter()
        for s in sessions:flags.update(s.rejections)
        out=dict(pending=pending,decided=approved,completed_unsealed=complete,
                 after=take(self.store,sessions),seals=sealed,hooks=counters,
                 rejected_changed_bindings=dict(flags),snapshot=self.cell.snapshot(self.store))
        for s in sessions:
            if s.case.mode=='reverse':out['order']=dict(starts=s.h.raw_starts,ends=s.h.raw_ends)
        return out
    async def student(self):
        # Shadow test only. The edited head makes its own call, and student actions
        # cannot enter the teacher store.
        before=self.store.current()
        sessions=[Session(self.store,Case(100+i,'none',n),self.permit('none'),self.tracker,self.cell)
                  for i,n in enumerate(PROBE)]
        await asyncio.gather(*(s.pause() for s in sessions))
        for s in sessions:s.decide()
        await asyncio.gather(*(s.resume() for s in sessions))
        correct=0
        for s in sessions:
            ((k,n,x),)=s.results
            need(x==exact(k,n),'tool result')
            correct+=int(k==ROSTER[int(n>=6)])
        need(self.store.current()==before,'student contaminated teacher')
        need(correct==self.cell.probe(self.store)['correct'],'student equivalence')
        return dict(trials=len(sessions),correct=correct,events=summarize(sessions),no_writes=True)
    def withdraw(self,key):
        old=self.store.current()
        self.perms[key].withdraw(self.store)
        need(reject(lambda:self.store.apply_current(old,lambda _:None)),'stale cut')
        need(reject(lambda:self.cell.probe(self.store)),'stale inference')
        need(reject(lambda:self.perms[key].register(self.store)),'revoked grant reused')
        self.refresh()
        return self.cell.snapshot(self.store)

async def trial():
    verify_source()
    with tempfile.TemporaryDirectory(prefix='sdk-live-') as td:
        t=perf_counter_ns()
        main=Activity(Path(td)/'main.sqlite')
        initial=main.store.current()
        need(not main.permit('unspecified').accept,'default consent')
        denied=await main.batch([Case(0,'none',2)])
        need(initial==main.store.current(),'no consent must mean no writes')
        seed=await main.batch(FIRST)
        observed=await main.student()
        special=await main.batch(SECOND)
        need(special['rejected_changed_bindings']=={'id':1,'method':1,'argument':1},'binding negatives')
        need(special['hooks']['checks_wrong']==2,'reject wrong task and wrong value')
        need(special['order']=={'starts':[0,1],'ends':[1,0]},'reverse order')
        need(main.tracker.peak>=2,'overlap not measured')
        need(main.cell.n==7 and seed['snapshot']['rows']==6,'active sample count')
        augmented=await main.student()
        after_b=main.withdraw('B')
        post=await main.student()
        fresh=Activity(Path(td)/'fresh.sqlite')
        cold=await fresh.batch([c for c in FIRST if c.group=='A'])
        need(fresh.cell.head==main.cell.head and fresh.cell.rows==main.cell.rows,'fresh user replay mismatch')
        need(after_b==cold['snapshot'],'fresh readout mismatch')
        after_a=main.withdraw('A')
        after_f=main.withdraw('F')
        need(not main.store.current().rows and main.cell.head is None,'withdraw to empty')
        need(main.cell.added==main.cell.removed==7,'signed edits')
        need(not NETWORK,'network attempt')
        need(untouched(main.path,main.tracker) and untouched(fresh.path,fresh.tracker),'privacy')
        result=dict(denied=denied,seed=seed,mixed=special,student_seed=observed,
                    student_after_mixed=augmented,student_after_B=post,withdraw_B=after_b,
                    withdraw_A=after_a,withdraw_F=after_f,
                    checks=dict(fresh_cold_replay_equal=True,clean_replay_hooks=cold['hooks'],
                       independent_dual_checks=main.cell.checks+fresh.cell.checks,
                       stale_cut_blocked=3,stale_inference_blocked=3,regrant_blocked=3,
                       canaries_absent_both_files=True,events_main=dict(main.stats),
                       peak_simultaneous_mock_calls=main.tracker.peak,
                       signed_edits=[main.cell.added,-main.cell.removed],network_events=dict(NETWORK)))
        for tracker in (main.tracker,fresh.tracker):
            for key in (tracker.marker,tracker.alias,tracker.reply_marker):
                need(key not in json.dumps(result),'raw report canary')
        timing=dict(end_to_end_ns=perf_counter_ns()-t,
                    refresh_ns=main.update_times+fresh.update_times)
    return result,timing

async def main():
    write=sys.argv[1:]==['--record']
    need(write or not sys.argv[1:],'use --record or no arguments')
    times=[]
    base=None
    for _ in range(5 if write else 1):
        result,t=await trial()
        if base is None:base=result
        need(base==result,'nonrepeatable summary')
        times.append(t)
    if write:
        for name,value in [('RESULT',base),('TIMING',dict(runs=times))]:
            (D/(name+'.json')).write_text(json.dumps(value,indent=1,sort_keys=True)+'\n')
    else:need(base==json.loads((D/'RESULT.json').read_text()),'frozen result divergence')
    print('ok',base['checks'],flush=True)
    print('student hits on 4',*[base[k]['correct'] for k in ('student_seed','student_after_mixed','student_after_B')])

if __name__=='__main__':asyncio.run(main())
