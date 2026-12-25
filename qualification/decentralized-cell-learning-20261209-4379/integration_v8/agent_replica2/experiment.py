"""Immutable SDK fixture, compact hub and two physically separate SQLite subscribers."""
from compact import *
from receipt import receipt
from run import Activity,FIRST,Case,Permission
from engine import NETWORK,verify_source
from learning import Inadmissible
import asyncio,tempfile
from collections import Counter
from copy import deepcopy
from time import perf_counter_ns

class Issuer:
    def __init__(self,path):
        self.path=path/'authority.sqlite'
        self.live={}
        self.hub=Compact(self.path)
        self.hooks=Counter()
        self.retired=set()
        self.removed=set()
        self.dirty=True
        self.m=None
        self.cold=None
        self.restarts=0
    async def collect(self,key,cases):
        need(all(c.group==key for c in cases),'one capture per consent')
        self.dirty=True
        if key not in self.live:
            # Capture is an ephemeral test instrument. It never shares a directory
            # with the checkpoint database that is being audited.
            td=tempfile.TemporaryDirectory(dir=self.path.parent,prefix='sdk-')
            src=Activity(Path(td.name)/'temporary.sqlite')
            if key=='renewed':src.perms[key]=Permission('renewed-scope','typed-integer-demo',True)
            if key=='renewed':src.perms[key].register(src.store)
            p=src.permit(key)
            tag=digest([EPOCH_KEY,p.grant])
            need(p.accept and tag not in self.retired,'grant')
            self.live[key]=(tag,src,td)
        tag,src,_=self.live[key]
        result=await src.batch(cases)
        self.hooks.update(result['hooks'])
        return tag
    def revoke(self,key):
        self.dirty=True
        tag,src,td=self.live.pop(key)
        self.removed.update(src.cell.rows)
        src.withdraw(key)
        need(src.cell.n==0 and len(src.store.current().rows)==0,'observer withdrawal')
        self.retired.add(tag)
        td.cleanup()
        need(not Path(td.name).exists(),'ephemeral capture directory')
        return tag
    def publish(self):
        groups={}
        observations=[]
        for tag,src,_ in self.live.values():
            cut=src.store.current()
            eligible=[x for x in cut.rows if x.verified]
            observations.extend(eligible)
            groups[tag]=sorted([[x.decision,x.features[0],x.action_index] for x in eligible])
        self.cold=(fit(cut._replace(rows=tuple(observations)),EPOCH,identity,verified=True)['head']
                   if observations else None)
        self.m=self.hub.publish(groups,self.retired)
        proof=independent_audit(self.path,self.removed)
        need(proof['head']==self.cold and proof['outputs']==outcomes(self.cold),'authority cold reference')
        self.dirty=False
        return self.m
    def current_rows_from_sdk(self):
        need(not self.dirty,'unpublished')
        return {tag:sorted([[r.decision,r.features[0],r.action_index]
                           for r in src.store.current().rows if r.verified])
                for tag,src,_ in self.live.values()}
    def restart_storage(self):
        self.hub.db.close()
        self.hub=Compact(self.path)
        self.restarts+=1
        need(self.hub.current()==self.m,'authority root')
        need(independent_audit(self.path,self.removed)['head']==self.cold,'authority rebuild')
    def release(self,peer,s):
        if not peer.online:return 'offline'
        if self.dirty:return 'in_transition'
        if s['root']!=digest(self.m):return 'behind'
        if not s['ready']:return 'gap'
        canonical=status(self.hub.db)
        if canonical['decision_set']!=s['decision_set']:return 'membership'
        if s['head']!=self.cold or s['outputs']!=outcomes(self.cold):return 'model'
        return 'ready' if self.cold is not None else 'empty'
    def packet(self,g):
        need(not self.dirty,'not published')
        return self.hub.packet(g)
    def close(self):
        for _,_,td in self.live.values():td.cleanup()
        self.hub.db.close()

class Peer:
    def __init__(self,path):
        path.mkdir()
        self.path=path/'checkpoint.sqlite'
        self.online=True
        self.task=None
        self.boots=0
        self.times=[]
    async def read(self):
        line=await asyncio.wait_for(self.task.stdout.readline(),timeout=30)
        need(bool(line),'child stopped')
        return json.loads(line)
    async def start(self):
        opts=['-S'] if sys.flags.no_site else []
        self.task=await asyncio.create_subprocess_exec(sys.executable,'-B',*opts,str(D/'compact.py'),
                 str(self.path),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
                 cwd=self.path.parent)
        msg=await self.read()
        need(msg['pid']==self.task.pid and msg['pid']!=os.getpid(),'pid')
        self.boots+=1
        return msg['state']
    async def rpc(self,op,**kw):
        if op not in ('stop','status'):need(self.online,'paused transport')
        body=(pack(dict(op=op,**kw))+'\n').encode()
        t=perf_counter_ns()
        self.task.stdin.write(body)
        await self.task.stdin.drain()
        if op in ('stop','crash_before','crash_after'):
            n=await asyncio.wait_for(self.task.wait(),timeout=10)
            need(n=={'stop':0,'crash_before':42,'crash_after':43}[op],'restart cause')
            self.task=None
            return
        response=await self.read()
        self.times.append((op,len(body),perf_counter_ns()-t))
        return response
    async def close(self):
        if self.task and self.task.returncode is None:await self.rpc('stop')
    async def install(self,m):
        change=await self.rpc('stage',mark=m)
        return change,await self.rpc('commit')
    async def restart(self):
        await self.close()
        return await self.start()
    async def fill(self,issuer,selected=None):
        x=await self.rpc('status')
        wanted=x['missing'] if selected is None else selected
        n=0
        for g in wanted:
            packet=issuer.packet(g)
            change=await self.rpc('fill',packet=packet)
            need(change['reason']=='filled','repair')
            x=change['status']
            n+=len(packet['rows'])
        return x,n

async def exercise(base):
    verify_source()
    start=perf_counter_ns()
    hub=Issuer(base)
    a,b=members=Peer(base/'left'),Peer(base/'right')
    steps=[]
    inventory={}
    def receipts(label):
        active=hub.current_rows_from_sdk()
        proof=[receipt(p.path,hub.m,hub.removed,active) for p in [hub,*members]]
        inventory[label]=proof
        return proof
    check=Counter()
    def verdict(peer,s,expected):
        reason=hub.release(peer,s)
        need(reason==expected,'release status '+reason)
        check[reason]+=1
    def audit(name,states):
        expected='ready' if hub.cold else 'empty'
        need(all(x['audit']=='complete' for x in receipts(name)),'independent receipt')
        src=independent_audit(hub.path,hub.removed)
        need(src['head']==hub.cold,'cold source')
        for peer,z in zip(members,states,strict=True):
            proof=independent_audit(peer.path,hub.removed)
            need(proof==z and z['root']==src['root'],'reopen from separate connection')
            verdict(peer,z,expected)
        steps.append(dict(name=name,rev=src['rev'],active=src['n'],groups=src['live_groups'],
                          retired=src['revoked'],total_retired_decisions=len(hub.removed),
                          digest=hub.cold['expected_head_digest'] if hub.cold else None,
                          history_counts=[src['history']]+[z['history'] for z in states]))
    async def catchup(m):
        await asyncio.gather(*(p.install(m) for p in members))
        filled=await asyncio.gather(*(p.fill(hub) for p in members))
        return [z for z,n in filled]
    try:
        await asyncio.gather(a.start(),b.start())
        need(a.task.pid!=b.task.pid and not os.path.samefile(a.path,b.path),'process isolation')
        ga,gb=await asyncio.gather(hub.collect('A',FIRST[:3]),hub.collect('B',FIRST[3:]))
        m1=hub.publish()
        z=await catchup(m1)
        audit('seed',z)

        # Hold B back at v1. v2 expands the original group. v3 introduces another group.
        b.online=False
        await hub.collect('B',[Case(8,'B',9,'partial')])
        m2=hub.publish()
        old_packet=hub.packet(gb)  # pre-withdrawal packet deliberately held in flight
        changed,x=await a.install(m2)
        need(changed['removed']==3 and x['missing']==[gb] and x['head'] is None,'changed group')
        verdict(a,x,'gap')
        x,sent=await a.fill(hub)
        need(sent==4 and x['n']==7,'replacement')
        verdict(a,x,'ready')
        gc=await hub.collect('F',[Case(14,'F',2),Case(15,'F',8)])
        m3=hub.publish()
        await a.install(m3)
        x,sent=await a.fill(hub)
        need(sent==2 and x['n']==9,'new group')
        verdict(a,x,'ready')
        y=await b.rpc('status')
        verdict(b,y,'offline')

        retired=hub.revoke('B')
        need(retired==gb and len(hub.removed)==4,'B withdrawal')
        verdict(a,x,'in_transition')
        m4=hub.publish()
        hub.restart_storage()
        try:hub.packet(gb)
        except Inadmissible:check['retired_packet_refused']+=1
        else:raise AssertionError('redistributed withdrawn payload')
        verdict(a,x,'behind')
        # A lost transaction cannot prove erasure. A and B are audited out of band.
        # Count residual rows while withholding any read, not as service output.
        def old_rows(p):
            with sqlite3.connect('file:'+str(p.path)+'?mode=ro',uri=True) as db:
                return db.execute('SELECT COUNT(*) FROM live WHERE grp=?',(gb,)).fetchone()[0]
        b.online=True
        await asyncio.gather(a.rpc('stage',mark=m4),b.rpc('stage',mark=m4))
        pre=[old_rows(p) for p in members]
        need(pre==[4,3],'committed preimages')
        await asyncio.gather(a.rpc('crash_before'),b.rpc('crash_after'))
        x,y=await asyncio.gather(a.start(),b.start())
        post=[old_rows(p) for p in members]
        need(post==[4,0] and y['missing']==[gc] and y['head'] is None,'commit boundary')
        verdict(a,x,'behind')
        verdict(b,y,'gap')
        neg=receipts('after_exit_before_recovery')
        need([r['audit'] for r in neg]==['complete','old_mark','missing_live_group'],'negative receipt')
        need([r['withdrawn_decisions_present'] for r in neg]==[0,4,0],'retired row negative')
        need(independent_audit(b.path,hub.removed)==y,'purge before fill')
        changed,x=await a.install(m4)
        need(changed['removed']==4 and x['ready'],'repeat mark')
        verdict(a,x,'ready')
        # Replayed delivery and an obsolete summary must not write a retired record.
        test=await b.rpc('fill',packet=old_packet)
        need(test['reason']=='retired' and test['status']==y,'late retired packet')
        stale,y2=await b.install(m2)
        need(stale['result']=='stale' and y2==y,'old mark')
        # Omitted group repair. First send a partial group on purpose.
        good=hub.packet(gc)
        bad=deepcopy(good)
        bad['rows'].pop()
        mismatch=await b.rpc('fill',packet=bad)
        need(mismatch['reason']=='wrong_commitment' and mismatch['status']==y,'incomplete group')
        y=await b.restart()
        verdict(b,y,'gap')
        y,sent=await b.fill(hub)
        need(sent==2,'partial repair')
        duplicate=await b.rpc('fill',packet=good)
        need(duplicate['reason']=='duplicate' and duplicate['status']==y,'idempotent group')
        audit('skip_to_revoke', [x,y])
        recovery=dict(before_commit_old_group=pre,after_process_exit_old_group=post,
            post_recovery_old_group=[old_rows(p) for p in members],
            missed_versions=2,previously_valid_rows_reused=3,live_rows_sent_to_recover=sent,
            retired_rows_requested_by_repair=0,all_live_rows=5,
            checkpoint_payload_bytes=len(pack(m4).encode()),
            targeted_packet_bytes=len(pack(good).encode()),
            all_active_packets_bytes=sum(len(pack(hub.packet(g)).encode()) for g in m4['groups']))
        # Current mark conflicts and monotonicity violations are rejected.
        conflict=deepcopy(m4)
        conflict['groups'][ga][1]='f'*64
        reply,after=await a.install(conflict)
        need(reply['result']=='conflict' and after==x,'same-revision disagreement')
        stale=deepcopy(m4)
        stale.update(rev=5,retired=[])
        reply,after=await a.install(stale)
        need(reply['result']=='tombstone_lost' and after==x,'erased tombstone')
        remove=deepcopy(m4)
        remove.update(rev=5)
        del remove['groups'][ga]
        reply,after=await a.install(remove)
        need(reply['result']=='unexplained_removal' and after==x,'no retirement evidence')

        fresh=await hub.collect('renewed',[Case(30,'renewed',9)])
        need(fresh!=gb,'new group id')
        m5=hub.publish()
        z=await catchup(m5)
        audit('renew',z)
        # The tag is unchanged for F but old snapshots may not write a new revision.
        old=await a.rpc('fill',packet=good)
        need(old['reason']=='wrong_revision' and old['status']==z[0],'old group revision')
        hub.revoke('A')
        hub.revoke('F')
        m6=hub.publish()
        z=await catchup(m6)
        audit('only_new_opt_in',z)
        hub.revoke('renewed')
        m7=hub.publish()
        z=await catchup(m7)
        audit('all_retired',z)
        hub.restart_storage()
        z=await asyncio.gather(a.restart(),b.restart())
        audit('cold_empty',z)
        need(len(hub.removed)==10 and not NETWORK,'closing checks')
        need(not hub.live,'fixture scopes')
        report=dict(sdk=dict(hub.hooks),steps=steps,reads=dict(check),recovery=recovery,receipts=inventory,
          rejected=dict(stale_revision=True,retired_delivery=True,bad_group=True,conflicting_mark=True,
            retirement_rollback=True,unexplained_removal=True,obsolete_group_packet=True),
          worker_starts=[p.boots for p in members],authority_storage_reopens=hub.restarts,
          environments=3,matched_views=len(steps)*3,logical_tables=['current','history','live'],
          retained_history_fields=['rev','digest'],terminal_raw_sample_rows=[0,0,0])
        timing=dict(elapsed_ns=perf_counter_ns()-start,rpc=[p.times for p in members])
        return report,timing
    finally:
        await asyncio.gather(*(p.close() for p in members))
        hub.close()

async def main():
    write=sys.argv[1:]==['--record']
    need(write or not sys.argv[1:],'use --record or no arguments')
    times=[]
    first=None
    for _ in range(5 if write else 1):
        with tempfile.TemporaryDirectory(prefix='group-compact-') as tmp:
            z,t=await exercise(Path(tmp))
        if first is None:first=z
        need(first==z,'nonrepeatable readout')
        times.append(t)
    if write:
        for name,x in [('RESULT',first),('TIMING',times)]:
            (D/(name+'.json')).write_text(json.dumps(x,sort_keys=True,indent=1)+'\n')
    else:need(first==json.loads((D/'RESULT.json').read_text()),'replay drift')
    print('ok',first['recovery'],first['reads'])

if __name__=='__main__':asyncio.run(main())
