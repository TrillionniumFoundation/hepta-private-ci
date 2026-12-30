"""Controlled local Android API 34 simulation. Policy and authority have distinct input channels."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mobile_alarm_gate import Gate,exact
from mobile_alarm_runtime import check,compile_ui,deps,offline,Worker

BASE=4102444800000


def digest(b):
    return sha256(b).hexdigest()


def encode(rows):
    return ''.join(f'{key}\t{epoch}\t{m}\t{flag}\n'
                   for key,(epoch,m,flag) in sorted(rows.items())).encode('ascii')


def shadow(rows,loaded):
    records=[]
    for k in loaded:
        epoch,m,flag=rows[k]
        check(flag=='A','materialized canceled entry')
        records.append([BASE+m*60000,f'local.demo.ring.{k}.{epoch}',f'local.demo.show.{k}.{epoch}'])
    return sorted(records)


class Fixture:
    """Trusted test controller. No path, Intent, pending operation or opcode is accepted from model output."""
    def __init__(self,root,repo,cp):
        self.folder=root
        self.repo=repo
        self.cp=cp
        self.state={}
        self.loaded=set()
        self.changes=[]
        self.profiles=[]
        self.worker=None
        self.gate=Gate(self.apply)
        self.site=root/'alarm.tsv'
        self.site.touch(mode=0o600,exist_ok=False)

    def launch(self):
        check(self.worker is None,'concurrent fixture')
        self.worker=Worker(self.folder,'jvm'+str(len(self.profiles)),self.repo,self.cp)
        check(self.worker.reply(limit=400)=='ready 34','runtime')
        self.loaded.clear()   # Separate Robolectric universes. Never infer a queue from the log.
        self.inspect()

    def finish(self):
        if self.worker:
            w=self.worker
            self.worker=None
            w.end()
            self.profiles.append(dict(w.count))

    def inspect(self,cmd='inspect'):
        reply=json.loads(self.worker.reply(cmd))
        records=shadow(self.state,self.loaded)
        nxt=reply['next']
        check(sorted(reply['shadow'])==records,'shadow queue')
        possible=[[t,show] for t,_,show in records if t==records[0][0]]
        check(nxt in possible if records else nxt is None,'public next alarm')
        raw=self.site.read_bytes()
        check(raw==encode(self.state)==reply['journal'].encode('ascii') and
              not list(self.folder.glob('alarm.tsv.*')),'independent disk or journal check')
        return dict(public=nxt,shadow=records,journal=digest(raw))

    def apply(self,op,p):
        check(op in ('create','withdraw','restore'),'operation')
        tx=p.tx
        if op=='create':
            check(tx not in self.state or self.state[tx][2]=='C','old entry')
        else:
            check(self.state.get(tx)==(p.epoch,p.minute,'A'),'unbound restore or withdrawal')
        if op=='withdraw':
            self.state[tx]=(p.epoch,p.minute,'C')
            self.loaded.discard(tx)
        else:
            check(tx not in self.loaded and p.start<=self.gate.now<p.stop,'invalid scheduling')
            self.state[tx]=(p.epoch,p.minute,'A')
            self.loaded.add(tx)
        cmd=f'{op} {tx} {p.epoch} {p.minute}'
        during=self.inspect(cmd)
        reopened=self.inspect()
        check(during==reopened,'reopen differs')
        self.changes.append(dict(op=op,tx=tx,epoch=p.epoch,minute=p.minute,clock=self.gate.now,
                                 during=during,reopened=reopened))

    def step(self,event,rows):
        start=len(self.changes)
        old=self.site.read_bytes()
        args={k:v for k,v in event.items() if k!='expect'}
        op=args.get('op')
        grant=self.gate
        if op=='grant' and exact(args,{'op','permit'}):
            status=grant.grant(args['permit'])
        elif op=='present' and exact(args,{'op','line'}):
            line=args['line']
            check(type(line) is int and 0<=line<len(rows),'model index')
            status=grant.submit(rows[line])
        elif op=='advance' and exact(args,{'op','tick'}):
            status=grant.advance(args['tick'])
        elif op=='withdraw' and exact(args,{'op','tx','epoch'}):
            status=grant.withdraw(args['tx'],args['epoch'])
        elif op=='restore' and exact(args,{'op','tx','epoch'}):
            status=grant.restore(args['tx'],args['epoch'],args['tx'] in self.loaded)
        elif op=='restart' and exact(args,{'op'}):
            self.finish()
            self.launch()
            status='fresh_jvm'
        elif op=='reopen' and exact(args,{'op'}):
            status='inspected'
        else:
            raise ValueError('unknown fixture control')
        now=self.inspect()
        if len(self.changes)==start:
            check(old==self.site.read_bytes(),'uncommanded persistence')
        check({k for k,r in self.state.items() if r[2]=='A'}==set(grant.active),'authority ledger')
        if 'expect' in event:
            check(status==event['expect'],'expected '+str(event['expect'])+', observed '+status)
        return dict(op=op,status=status,tick=grant.now,read=now,
                    effects=self.changes[start:],jvm=len(self.profiles))


def run(repo,policy,authority):
    # This CLI runs offline from startup of the fixture through shutdown of every worker.
    offline()
    cp=deps(repo)
    data=policy.read_bytes()
    plan=authority.read_bytes()
    check(len(data)<=262144 and len(plan)<=262144,'oversized fixture')
    rows=data.decode('utf8').splitlines()
    events=[json.loads(line) for line in plan.decode('utf8').splitlines()]
    check(0<len(rows)<=256 and 0<len(events)<=256 and
          all(type(e) is dict for e in events) and sum(e.get('op')=='restart' for e in events)<=3,
          'test size')
    records=[]
    with TemporaryDirectory(prefix='mobile-alarm-') as d:
        root=Path(d)
        compile_ui(root,cp)
        app=Fixture(root,repo,cp)
        try:
            app.launch()
            for index,event in enumerate(events):
                record=app.step(event,rows)
                records.append(record)
                if (index+1)%10==0:
                    print('validated',index+1,file=sys.stderr,flush=True)
            check(not app.loaded and not app.gate.active and not app.gate.permits,'unfinished fixture')
        finally:
            app.finish()
    return dict(schema='android.alarm.fixture.v1',simulation=True,api=34,delivery=False,
                physical_device=False,policy=digest(data),authority=digest(plan),records=records,
                jvms=app.profiles,counts=dict(Counter(r['status'] for r in records)),
                effect_counts=dict(Counter(e['op'] for e in app.changes)))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('repo','policy','authority'):
        p.add_argument(name,type=Path)
    print(json.dumps(run(**vars(p.parse_args())),sort_keys=True,separators=(',',':')))
