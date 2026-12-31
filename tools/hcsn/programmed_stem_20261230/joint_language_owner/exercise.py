"""One process per command, real crashes, single- and double-copy recovery probes."""
import json
from pathlib import Path
import subprocess,sys
from material import blob,sha,ROUTES
import state_owner as st
from consume import STEPS

D=Path(__file__).resolve().parent


class Test:
    def __init__(self,lab):
        self.lab=lab
        self.cmd=[sys.executable,'-IB',str(D/'state_owner.py'),str(lab)]
        self.denied=[]
        self.counts=dict(processes=0,reads=0,extended=0,crashed=0)
        self.obs=[]
        self.old=None

    def call(self,body,deny='',exit_code=0):
        p=subprocess.run(self.cmd,input=blob(body),capture_output=True,timeout=180)
        self.counts['processes']+=1
        assert p.returncode==exit_code,p.stderr.decode()[-500:]
        if exit_code:
            assert not p.stdout and not deny
            self.counts['crashed']+=1
            return
        r=json.loads(p.stdout)
        if deny:
            assert not r['ok'],deny
            self.denied.append(deny)
            return
        assert r['ok'],(body,r)
        return r['reply']

    def race(self,msg):
        pair=[subprocess.Popen(self.cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE) for _ in range(2)]
        for p in pair:
            p.stdin.write(blob(msg))
            p.stdin.close()
        results=[json.loads(p.stdout.read()) for p in pair]
        assert all(p.wait()==0 for p in pair)
        assert sorted(v['ok'] for v in results)==[False,True]
        assert next(v['reply'] for v in results if v['ok'])==msg['expected']+1
        self.counts['processes']+=2
        self.denied.append('competing_writer')

    def advance(self,n):
        msg=dict(op='advance',expected=n-1,role=STEPS[n-1],grant=st.verb(n))
        if n==2:
            self.call(dict(msg,stop='prepared'),exit_code=71)
            self.check(1,'12',1)
        if n==7:
            self.race(msg)
        elif n in (8,10):
            self.call(dict(msg,stop='committed'),exit_code=72)
            self.check(n,'12',n)
        else:
            assert self.call(msg)==n
        self.call(msg,'already_'+str(n))

    @staticmethod
    def request(epoch,scope='12',more=False):
        return dict(op='query',expected=epoch,source=scope,scope=scope,grant=st.READ,extend=more)

    def check(self,epoch,scope,owner,more=False):
        result=self.call(self.request(epoch,scope,more))
        assert result['owner']==owner and result['scope']==scope
        assert result['epoch']==epoch and result['authority'] is False
        if scope=='old':
            if self.old is None:self.old=result['table'],result['prior']
            assert self.old==(result['table'],result['prior']) and owner==1
        self.counts['reads']+=1
        if more:
            assert result['end']==(5 if 2<=owner<=7 else 29)
            self.counts['extended']+=1
        self.obs.append([epoch,scope,owner,result['end']])
        return result['table']

    def disturb(self,n,file,new,reason,scope='12',more=False):
        path=self.lab/file
        before=path.read_bytes()
        try:
            if new is None:path.unlink()
            else:path.write_bytes(new)
            self.call(self.request(n,scope,more),reason)
        finally:path.write_bytes(before)

    def run(self):
        self.call(dict(op='init'),'missing_boot_grant')
        assert self.call(dict(op='init',approved=st.INIT))==0
        self.call(dict(op='init',approved=st.INIT),'reinitialize')
        self.call(self.request(0),'empty')
        self.call(dict(op='advance',expected=0,role='root'),'default_write')
        self.advance(1)
        self.call(dict(op='query',expected=1,source='12',scope='12'),'default_read')
        self.call(dict(self.request(1),scope='84'),'source_conflict')
        self.call(self.request(1,'unknown'),'unknown')
        self.call(dict(self.request(1),grant=st.ATTACH),'cross_permission')
        self.call(dict(self.request(1),expected=True),'wrong_type')
        self.call(dict(op='advance',expected=1,role='84',grant=st.ATTACH),'skip_source')
        root=self.check(1,'old',1,True)
        self.check(1,'12',1)
        children={}
        for i,scope in enumerate(ROUTES,2):
            self.advance(i)
            children[scope]=self.check(i,scope,i,True)
            assert children[scope]!=root
        assert len(set(children.values()))==6
        self.check(7,'old',1)
        ledger=self.lab/'ledger'
        witness=self.lab/'witness'
        older={p:p.read_bytes() for p in (ledger/'ack',witness/'head')}
        # A missing old-domain owner means a merge cannot become the active version.
        x=self.lab/'archive'/'1'/'case-1.anchor'
        data=x.read_bytes()
        x.unlink()
        try:
            self.call(dict(op='advance',expected=7,role='merged',grant=st.ATTACH),'old_missing')
        finally:x.write_bytes(data)
        self.check(7,'12',2)
        self.advance(8)
        self.check(8,'old',1,True)
        merged=self.check(8,'84',8,True)
        assert merged not in {*children.values(),root}
        self.call(self.request(7),'old_ticket_after_merge')
        self.call(dict(op='advance',expected=8,role='split_again',grant=st.ATTACH),'unauthorized_rollback')
        self.advance(9)
        for i,s in enumerate(ROUTES,2):
            assert self.check(9,s,i,s=='84')==children[s]
        # Same runtime version and role, different deployment epoch.
        self.call(self.request(7,'84'),'earlier_same_runtime')
        self.advance(10)
        assert self.check(10,'84',10,True)==root
        self.advance(11)
        assert self.check(11,'2701',11,True)==merged
        self.check(11,'old',1)
        self.call(self.request(8,'2701'),'earlier_same_weights')
        self.advance(12)
        assert self.check(12,'12',12,True)==root
        self.check(12,'old',1,True)
        self.call(dict(op='advance',expected=12,role='merged',grant=st.ATTACH),'no_more_grants')
        # Check individual faults and entire historical copies on disposable files.
        self.disturb(12,'witness/head',None,'witness_offline')
        self.disturb(12,'witness/head',older[witness/'head'],'witness_behind')
        self.disturb(12,'ledger/ack',older[ledger/'ack'],'ack_behind')
        self.disturb(12,'ledger/12.json',None,'missing_latest')
        self.disturb(12,'ledger/5.json',b'{}','changed_ancestor')
        self.disturb(12,'archive/12/table.col',(self.lab/'archive/11/table.col').read_bytes(),'wrong_table')
        self.disturb(12,'archive/1/case-1',None,'lost_old_archive','old')
        self.disturb(12,'tables/root.in',(self.lab/'tables/merged.in').read_bytes()[:-1],'altered_request')
        self.disturb(12,'catalog.json',b'{}','lost_manifest')
        approval=json.loads((self.lab/'tables/release.json').read_bytes())
        approval['sources']['merged']['gate']['validation']['brier']+=.25
        self.disturb(12,'tables/release.json',blob(approval),'forged_review')
        self.disturb(12,'tables/root-12.extra',b'\x08'+b'\0'*8,'altered_query',more=True)
        # Primary snapshot old + independent head current. Then rewind both and all visible records.
        current={p:p.read_bytes() for p in older}
        suffix={p:p.read_bytes() for p in [ledger/f'{i}.json' for i in range(8,13)]}
        try:
            for p in suffix:p.unlink()
            (ledger/'ack').write_bytes(older[ledger/'ack'])
            self.call(self.request(7),'old_primary_vs_new_fence')
            (witness/'head').write_bytes(older[witness/'head'])
            assert self.check(7,'12',2)==children['12']
        finally:
            for p,v in {**current,**suffix}.items():p.write_bytes(v)
        self.call(self.request(7),'stale_after_repair')
        assert self.check(12,'12',12)==root
        return dict(events=12,counts=self.counts,blocked=self.denied,observed=self.obs,
                    old_scope_constant=True,simultaneous_rewind_accepted=True,
                    same_payload_reactivation=True,prepared_crash_at=2,committed_crash_at=[8,10])
