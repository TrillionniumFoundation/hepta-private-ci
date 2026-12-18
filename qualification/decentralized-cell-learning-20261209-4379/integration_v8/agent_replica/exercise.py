"""Two child processes, two independent SQLite journals, one explicit consent authority."""
from common import *
from source import Source,FIRST,SECOND,Case,Permission,NETWORK
from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import asyncio,sqlite3,os

class Remote:
    def __init__(self,path):
        path.mkdir()
        self.path=path/'replica.sqlite'
        self.task=None
        self.connected=True
        self.cost=Counter()
        self.times=[]
        self.restarts=-1
    async def start(self):
        self.restarts+=1
        opts=['-S'] if sys.flags.no_site else []
        self.task=await asyncio.create_subprocess_exec(sys.executable,'-B',*opts,str(HERE/'worker.py'),
                 str(self.path),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,cwd=self.path.parent)
        ack=await self.receive()
        need(ack['pid']==self.task.pid and self.task.pid!=os.getpid(),'worker identity')
        return ack['state']
    async def receive(self):
        data=await asyncio.wait_for(self.task.stdout.readline(),timeout=30)
        need(bool(data),'worker exited unexpectedly')
        return json.loads(data)
    async def rpc(self,op,**kwargs):
        if op not in ('inspect','stop'):need(self.connected,'transport paused')
        body=(pack(dict(op=op,**kwargs))+'\n').encode()
        self.cost['commands']+=1
        if op in ('prepare','checkpoint'):
            self.cost[op+'_bytes']+=len(body)
            self.cost[op+'_calls']+=1
        t=perf_counter_ns()
        self.task.stdin.write(body)
        await self.task.stdin.drain()
        if op in ('stop','abort-before-commit','lose-ack'):
            result=await asyncio.wait_for(self.task.wait(),timeout=10)
            need(result=={'stop':0,'abort-before-commit':31,'lose-ack':32}[op],'exit phase')
            self.task=None
            return
        result=await self.receive()
        self.times.append((op,perf_counter_ns()-t))
        return result
    async def deliver(self,events):
        change=await self.rpc('prepare',events=events)
        return await self.rpc('commit'),change['changes']
    async def close(self):
        if self.task is not None and self.task.returncode is None:await self.rpc('stop')
    def visible(self):
        with sqlite3.connect('file:'+str(self.path)+'?mode=ro',uri=True) as db:
            return json.loads(db.execute('SELECT state FROM replica WHERE id=1').fetchone()[0])['seq']
    def retained(self,tag):
        with sqlite3.connect('file:'+str(self.path)+'?mode=ro',uri=True) as db:
            rows=[json.loads(z) for z, in db.execute('SELECT frame FROM journal')]
            return sum(x['kind']=='add' and x['row'][0]==tag for x in rows)

async def experiment(root):
    t0=perf_counter_ns()
    (root/'authority').mkdir()
    source=Source(root/'authority')
    a,b=workers=Remote(root/'replica-A'),Remote(root/'replica-B')
    ledger=[]
    checks=Counter()
    decisions=Counter()
    wire=[]
    def judge(peer,offer,expected):
        ok=source.check(offer,peer.connected)
        need(ok==expected,'authority expected '+expected+' got '+ok)
        decisions[ok]+=1
        return ok
    def support(label,*states):
        for w,z in zip(workers,states,strict=True):
            judge(w,z,'ready' if source.cold else 'empty')
            need(z['n']==len(source.rows) and z['head']==source.cold and z['outputs']==outcomes(source.cold),
                 'cold Q24 mismatch')
            checks['matched_views']+=1
            checks['nonempty_views']+=int(z['head'] is not None)
        ledger.append(dict(name=label,revision=source.seq,active=len(source.rows),tombstones=len(source.tombs),
                           digest=source.cold['expected_head_digest'] if source.cold else None,
                           head_present=source.cold is not None,score_hits=sum(
                               y==int(x>=6) for x,y in zip(PROBE,outcomes(source.cold)))))
    async def publish(events):
        wire.extend(events)
        batch=await asyncio.gather(*(w.deliver(events) for w in workers))
        return [r[0] for r in batch]
    try:
        boot=await asyncio.gather(*(w.start() for w in workers))
        need(a.task.pid!=b.task.pid and a.path.parent!=b.path.parent and
             not os.path.samefile(a.path,b.path),'isolation')
        need(all(z['seq']==0 for z in boot),'clean start')
        # The first publication comes from three actually approved SDK invocations.
        ev1=await source.batch(FIRST[:3])
        wire+=ev1
        need(len(ev1)==3,'source seeds')
        left=[ev1[2],ev1[0],ev1[1],ev1[0]]
        right=list(reversed(ev1))
        both=await asyncio.gather(a.rpc('prepare',events=left),b.rpc('prepare',events=right))
        need(both[0]['changes']['duplicate']==1 and all(z['next_seq']==3 for z in both),'same source')
        need(a.visible()==b.visible()==0,'prepared state leaked')
        checks['overlapping_transactions']+=1
        support('first_group',*await asyncio.gather(a.rpc('commit'),b.rpc('commit')))

        ev2=await source.batch(FIRST[3:])
        wire+=ev2
        await asyncio.gather(a.rpc('prepare',events=ev2),b.rpc('prepare',events=ev2))
        need(a.visible()==b.visible()==3,'prepared state leaked')
        checks['overlapping_transactions']+=1
        await asyncio.gather(a.rpc('lose-ack'),b.rpc('abort-before-commit'))
        recovered=await asyncio.gather(*(w.start() for w in workers))
        recovery=[z['seq'] for z in recovered]
        need(recovery==[6,3],'commit boundary')
        judge(a,recovered[0],'ready')
        judge(b,recovered[1],'behind')
        (aa,ack),(bb,pending)=await asyncio.gather(a.deliver(ev2),b.deliver([ev2[2],ev2[0]]))
        need(ack==dict(duplicate=3) and aa==recovered[0],'non-idempotent replay')
        need(bb['seq']==4 and bb['pending']==1,'gap not held')
        judge(b,bb,'gap')
        bb,repaired=await b.deliver([ev2[1]])
        need(repaired['applied']==2,'gap fill')
        support('ack_replay_and_gap',aa,bb)

        # A contradictory duplicate is never a training input. It freezes the journal.
        changed=deepcopy(ev2[1])
        changed['row'][2]=1-changed['row'][2]
        aa,conflict=await a.deliver([changed])
        need(conflict['conflict']==1 and aa['head']==bb['head'],'duplicate conflict')
        judge(a,aa,'quarantined')
        await a.close()
        aa=await a.start()
        judge(a,aa,'quarantined')
        aa=await a.rpc('checkpoint',snapshot=source.checkpoint())
        aa,old=await a.deliver([ev2[1]])
        need(old=={'superseded':1},'checkpoint history')
        support('conflict_repaired',aa,bb)

        # Withhold a real, already-issued SDK addition on B. Keep B's local process
        # and durable data alive. No authorization or delivery is available to it.
        inflight=await source.batch(SECOND)
        wire+=inflight
        need(len(inflight)==1 and source.seq==7,'one verified mixed row')
        b.connected=False
        aa,_=await a.deliver(inflight)
        judge(a,aa,'ready')
        stale=await b.rpc('inspect')
        judge(b,stale,'offline')
        before=aa
        source.host.withdraw('B')
        # Authority cut has changed but the publication journal has not caught up.
        judge(a,before,'unpublished')
        remove=source.sync()
        wire+=remove
        need(len(remove)==1 and remove[0]['kind']=='revoke' and source.seq==8,'B withdrawal')
        tag=remove[0]['grant']
        judge(a,before,'behind')
        aa,removed=await a.deliver(remove)
        need(removed['minus']==4,'group delta')
        judge(a,aa,'ready')
        diagnostic=await b.rpc('inspect')
        need(stale==diagnostic,'partitioned view changed')
        judge(b,diagnostic,'offline')
        await b.close()
        bb=await b.start()
        need(bb==stale and bb['n']==6,'offline restart should retain stale files')
        judge(b,bb,'offline')
        island=dict(stale_rows=bb['n'],current_rows=aa['n'],withdrawn_rows_on_offline_worker=b.retained(tag),
                    old_probe_calls_different=sum(l!=r for l,r in zip(bb['outputs'],aa['outputs'],strict=True)),
                    probe_count=len(PROBE),stale_state_equal_after_restart=True)
        b.connected=True
        judge(b,bb,'behind')
        # The withdrawal arrives before seq 7. Neither prefix may be released.
        bb,queued=await b.deliver(remove)
        need(bb['seq']==6 and bb['pending']==1,'revoke not staged')
        judge(b,bb,'gap')
        bb,late=await b.deliver(inflight)
        need(late['applied']==2 and late['plus']==1 and late['minus']==4,'drain late add and withdrawal')
        support('withdrawn_after_partition',aa,bb)
        island['retained_add_records_after_catchup']=b.retained(tag)
        need(island['retained_add_records_after_catchup']==4,'historical retention')
        # Recovery with a distinct new grant must not reactivate the old rows.
        grant=Permission('grant-B-renewed','typed-integer-demo',True)
        grant.register(source.host.store)
        source.host.perms['renewed']=grant
        renewal=await source.batch([Case(30,'renewed',8)])
        need(renewal[0]['row'][0]!=tag and len(source.rows)==4,'distinct permission')
        aa,bb=await publish(renewal)
        support('fresh_opt_in',aa,bb)
        for w in workers:
            replay,dup=await w.deliver(inflight)
            need(dup.get('duplicate')==1 and replay['n']==4,'revived old label')
            judge(w,replay,'ready')
        source.host.withdraw('renewed')
        aa,bb=await publish(source.sync())
        support('withdraw_new_grant',aa,bb)

        # This owner has one class only. The next real observation leaves the
        # fitted intercept and all weights unchanged. A digest-only gate would pass.
        same_head_candidate=aa
        extra=await source.batch([Case(31,'A',2)])
        need(source.cold==same_head_candidate['head'] and len(source.rows)!=aa['n'],'equal-head witness')
        judge(a,same_head_candidate,'behind')
        aa,bb=await publish(extra)
        support('same_head_different_membership',aa,bb)
        source.host.withdraw('A')
        final=source.sync()
        wire+=final
        aa,_=await a.deliver(final)
        judge(b,bb,'behind')
        # The checkpoint contains no inactive rows. A separate historical replay follows
        # deliberately, to test that old envelopes cannot reactivate a decision.
        snap=source.checkpoint()
        need(not snap['rows'] and len(snap['blocked'])==3,'empty checkpoint')
        bb=await b.rpc('checkpoint',snapshot=snap)
        bb,history=await b.deliver(wire)
        need(history=={'superseded':len(wire)} and bb['journal']==0,'old prefix survived checkpoint')
        support('withdraw_all',aa,bb)
        await asyncio.gather(*(w.close() for w in workers))
        final_states=await asyncio.gather(*(w.start() for w in workers))
        support('restart_empty',*final_states)
        need(source.durable()==len(wire)==12 and not NETWORK,'source facts')
        need(source.host.cell.added==source.host.cell.removed==9,'source contributions')
        raw_bytes=[p.read_bytes() for w in workers for p in w.path.parent.iterdir() if p.is_file()]
        for value in [source.host.tracker.marker,source.host.tracker.alias,source.host.tracker.reply_marker]:
            need(all(value.encode() not in raw for raw in raw_bytes),'raw fixture marker')
        summary=dict(source=dict(published=len(wire),adds=9,withdrawals=3,eligible_after=0,
                        sdk_hooks=dict(source.events),wire_payload_bytes=sum(len(pack(e).encode()) for e in wire)),
                     controls=dict(independent_workers=2,disjoint_directories=True,**checks),
                     release_decisions=dict(decisions),steps=ledger,island=island,
                     replay=dict(restart_after_commit_and_before_commit=recovery,acknowledged_again=ack,
                        gap_fill=repaired,late_before_tombstone=late,conflict_persisted=True,
                        identical_head_older_membership_blocked=True,history_ignored=history['superseded']),
                     local=dict(restarts=[w.restarts for w in workers],
                        journal_count_after_final=[z['journal'] for z in final_states],
                        traffic=[dict(w.cost) for w in workers]))
        timing=dict(elapsed_ns=perf_counter_ns()-t0,worker_rpc=[w.times for w in workers])
        return summary,timing
    finally:
        await asyncio.gather(*(w.close() for w in workers))
        source.db.close()

async def main():
    record=sys.argv[1:]==['--record']
    need(record or not sys.argv[1:],'use --record or no arguments')
    out=None
    measurements=[]
    for _ in range(5 if record else 1):
        with TemporaryDirectory(prefix='replica-sdk-') as d:
            result,t=await experiment(Path(d))
        if out is None:out=result
        need(out==result,'non-deterministic structure')
        measurements.append(t)
    if record:
        for name,obj in [('RESULT',out),('TIMING',measurements)]:
            (HERE/(name+'.json')).write_text(json.dumps(obj,indent=1,sort_keys=True)+'\n')
    else:need(out==json.loads((HERE/'RESULT.json').read_text()),'replica result drift')
    print('ok',out['controls'],out['release_decisions'],out['island'])

if __name__=='__main__':asyncio.run(main())
