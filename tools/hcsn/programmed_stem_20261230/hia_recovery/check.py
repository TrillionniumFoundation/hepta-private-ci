"""Reproducible synthetic cold restarts, compare-and-swap race and crash boundaries."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from package import HERE,TREE,stage,pins,sha,stamp


def check(value,label):
    if not value:
        raise AssertionError(label)


def fresh(root,request,exitcode=0):
    cp = subprocess.run([sys.executable,'-B',str(HERE/'worker.py'),str(root)],cwd=HERE,
            env=dict(os.environ,TMPDIR=str(root),TMP=str(root),TEMP=str(root),
                     PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),
            text=True,input=json.dumps(request),capture_output=True,timeout=60)
    check(cp.returncode==exitcode,(cp.returncode,cp.stderr[-1200:]))
    if exitcode:
        check(not cp.stdout,'unexpected crash response')
        return {}
    return json.loads(cp.stdout)


class Trial:
    def __init__(self,root,text):
        self.root = root
        self.job = root/'job'
        self.cmd = dict(task='calendar_set',text=text,generation=7)
        self.workers = 0
        self.ref = self.run('reference')
        self.state = self.run('create')
        self.total = self.ref['binding']['total']
        self.forward = self.ref['n']+self.ref['m']
        check(self.state['binding']==self.ref['binding'],'origin')
        self.ticks = [0]
        self.calls = [0,0]
        self.accepted = []
        self.rejected = Counter()
        self.marks = []
        self.words = 0
        self.maximum = 0
        self.verify(0,self.state)

    def run(self,op,exitcode=0,**extra):
        self.workers += 1
        return fresh(self.root,dict(self.cmd,op=op)|extra,exitcode)

    def request(self,stop,**opts):
        return dict(ticket=self.state['ticket'],plan=self.state['binding']['plan'],
                    start=self.ticks[-1],stop=stop)|opts

    def obj(self,ticket=None):
        if ticket is None:
            ticket = self.state['ticket']
        return self.job/'objects'/(ticket['object']+'.json')

    def verify(self,tick,result):
        ref = self.ref
        ticket = result['ticket']
        check(ticket['tick']==tick and ticket['seq']==len(self.ticks)-1,'wrong increment')
        check(result['binding']==ref['binding'],'binding')
        raw = self.obj(ticket).read_bytes()
        check(ticket['object']==sha(raw),'latest hash')
        packet = json.loads(raw)
        check(packet['meta']['tick']==tick and packet['meta']['seq']==ticket['seq'],'packet tick')
        previous = self.state['ticket']['object'] if tick else None
        check(packet['meta']['previous']==previous,'predecessor')
        if tick:
            check(packet['registers']==ref['trace'][tick-1],'checkpoint state')
        check(packet['reverse']==ref['pulses'][self.forward:tick],'checkpoint pulses')
        self.maximum = max(self.maximum,len(raw))
        if tick==self.total:
            check(result['ids']==ref['ids'] and result['spans']==ref['spans'],'terminal')
        else:
            check('ids' not in result and 'spans' not in result,'early output')

    def record(self,result):
        a = self.ticks[-1]
        b = result['ticket']['tick']
        check(a<b and result['ticket']['line']==self.state['ticket']['line'],'progress')
        self.ticks.append(b)
        self.verify(b,result)
        need = [(9*(self.ref['n']+1)+5)*(b-a),(11*(self.ref['n']+1)+8)*(b-a)]
        check(result['calls']==need,'prefix replay or lost calls')
        self.calls = [x+y for x,y in zip(self.calls,need)]
        check(result['trace']==self.ref['trace'][a:b] and
              result['pulses']==self.ref['pulses'][a:b],'frame mismatch')
        self.words += sum(map(len,result['trace']))
        self.accepted.append([a,b,stamp([result['trace'],result['pulses']])])
        self.state = {k:v for k,v in result.items() if k not in ('calls','trace','pulses')}

    def step(self,stop):
        r = self.run('advance',**self.request(stop))
        check('error' not in r,r.get('error'))
        self.record(r)

    def unchanged(self):
        check(self.run('status')==self.state,'non-atomic failure')

    def refuse(self,code,op='advance',**overrides):
        query = self.request(self.total) if op=='advance' else {}
        result = self.run(op,**(query|overrides))
        check(result.get('error')==code,(code,result.get('error')))
        self.rejected[code] += 1
        return result

    def mark(self,description):
        self.marks.append(description)

    def report(self,full=True):
        self.unchanged()
        if full:
            check(self.calls==self.ref['calls'] and self.ticks[-1]==self.total,'episode')
        return dict(n=self.ref['n'],m=self.ref['m'],total=self.total,
                    binding=self.ref['binding'],cuts=self.ticks,
                    frames_compared=sum(b-a for a,b,_ in self.accepted),
                    state_words_compared=self.words,calls_compared=self.calls,
                    segments=self.accepted,workers=self.workers,max_object_bytes=self.maximum,
                    terminal_ids=self.state.get('ids'),checks=self.marks,
                    refusals=dict(sorted(self.rejected.items())))


@contextmanager
def trial(text):
    with tempfile.TemporaryDirectory(prefix='private-',dir=HERE) as work:
        root = Path(work)
        stage(root)
        yield Trial(root,text)


def intact():
    out = {}
    for name,text,cuts in (
            ('english','both at 05:09 and 15:31',[1,23,28,29,30,35,36,51,52]),
            ('chinese','分别05:09和15:31提醒',[7,15,18,21,23,32,33]),
            ('no_hits','nothing',[6,7,8,14])):
        with trial(text) as x:
            for stop in cuts:
                x.step(stop)
            x.refuse('interval')
            out[name] = x.report()
    return out


def binding():
    with trial('between 05:09 and 15:31') as x:
        old = x.state['ticket']
        x.step(23)
        same = x.run('reference',text='Between 05:09 and 15:31')
        check(same['binding']['input']!=x.ref['binding']['input'] and
              same['binding']['plan']==x.ref['binding']['plan'],'normalization witness')
        x.refuse('wrong_input',text='Between 05:09 and 15:31')
        x.mark('same_plan_different_case')
        diff = x.run('reference',text='both at 05:09 and 15:31')
        check(diff['binding']['plan']!=x.ref['binding']['plan'] and
              (diff['n'],diff['m'])==(x.ref['n'],x.ref['m']) and diff['ids']!=x.ref['ids'],
              'shape collision')
        x.refuse('wrong_plan',plan=diff['binding']['plan'])
        x.refuse('wrong_input','status',text='both at 05:09 and 15:31')
        x.mark('same_shape_different_plan_and_outputs')
        x.refuse('wrong_version',generation=8)
        x.refuse('request','status',task='unknown')
        x.refuse('exists','create')
        x.refuse('stale_ticket',ticket=old)
        for key,value in (('tick',22),('seq',2),('line',old['line']+'0'),
                          ('object',old['object']),('seq',True)):
            x.refuse('stale_ticket',ticket=x.state['ticket']|{key:value})
        x.refuse('ticket',ticket=None)
        for opts in (dict(start=22),dict(start=24),dict(stop=23),dict(stop=22),
                     dict(start=23.0),dict(stop=True),dict(stop=53)):
            x.refuse('interval',**opts)
        x.refuse('budget',budget=-1)
        x.unchanged()
        for name in ('loop_field/WEIGHTS.json','loop_action/WEIGHTS.json',
                     'hia_feedback/gate_q48.core.json','hia_feedback/mass_q24.so.base64',
                     'hia_loop_batch/dispatch.c'):
            staged = x.root/'engine'/name
            backup = staged.read_bytes()
            try:
                staged.write_bytes(backup+b' ')
                x.refuse('dependency_drift')
            finally:
                staged.write_bytes(backup)
            x.mark('refused_changed_'+name)
        # Packet mutations deliberately affect only the temporary replica.
        p = x.obj()
        backup = p.read_bytes()
        try:
            p.unlink()
            x.refuse('missing_packet')
            for raw in (b'',backup[:len(backup)//2],backup[:-1],backup+b' ',
                        bytes([backup[0]^1])+backup[1:],x.obj(old).read_bytes(),
                        b' '*131073):
                p.write_bytes(raw)
                x.refuse('packet_digest')
        finally:
            p.write_bytes(backup)
        x.mark('deleted_empty_two_truncations_extension_bitflip_replay_oversize')
        db = x.job/'trusted/latest.db'
        removed = db.with_suffix('.hold')
        try:
            db.rename(removed)
            x.refuse('missing_anchor')
            check(not db.exists(),'implicit reinitialization')
        finally:
            removed.rename(db)
        x.unchanged()
        x.step(x.total)
        return x.report()


def aborts():
    with trial('both at 05:09 and 15:31') as x:
        x.step(23)
        stop = 36
        per = 20*(x.ref['n']+1)+13
        cost = per*(stop-x.ticks[-1])
        x.refuse('budget',budget=True)
        for b in (0,1,per-1,per,7*per+2,cost-1):
            error = x.refuse('operator_rejected',stop=stop,budget=b)
            check(error['status']==7 and sum(error['calls'])==b,'wrong call cut')
            x.unchanged()
            x.mark(dict(budget=b,completed_calls=error['calls']))
        x.step(stop)
        x.step(x.total)
        return x.report()


def interruptions():
    with trial('both at 05:09 and 15:31') as x:
        x.step(23)
        q = x.request(30)
        for cut,code in (('object_durable',70),('before_commit',71)):
            x.run('advance',code,**q,cut=cut)
            x.unchanged()
            orphaned = list((x.job/'objects').glob('*.json'))
            check(len(orphaned)==3,'orphan object count')
            x.mark(dict(worker_exit=code,cut=cut,durable_tick=x.ticks[-1]))
        x.step(30)
        check(len(list((x.job/'objects').glob('*.json')))==3,'retry was not deterministic')
        x.mark('retry_reused_exact_orphan_digest')
        x.step(x.total)
        return x.report()


def ack_lost():
    with trial('both at 05:09 and 15:31') as x:
        x.step(30)
        q = x.request(36)
        x.run('advance',72,**q,cut='after_commit')
        x.refuse('stale_ticket',**q)
        recovered = x.run('status')
        x.ticks.append(36)
        x.verify(36,recovered)
        x.mark(dict(worker_exit=72,cut='after_commit',durable_tick=36,
                    missing_trace=[30,36],registers_and_pulses_checked_at=36))
        x.state = recovered
        x.step(x.total)
        check(x.state['ids']==[1,5],'lost output history')
        return x.report(full=False)


def race():
    with trial('分别05:09和15:31提醒') as x:
        x.step(15)
        q = x.request(21)
        x.workers += 2
        with ThreadPoolExecutor(max_workers=2) as pool:
            pair = [pool.submit(fresh,x.root,dict(x.cmd,op='advance',race=side,**q))
                    for side in ('left','right')]
            out = [f.result(timeout=65) for f in pair]
        check(all((x.root/side).is_file() for side in ('left','right')),'barrier')
        ok = [r for r in out if 'error' not in r]
        fail = [r for r in out if 'error' in r]
        check(len(ok)==1 and fail==[{'error':'lost_race'}],'linearization')
        x.rejected['lost_race'] += 1
        x.record(ok[0])
        x.unchanged()
        x.refuse('stale_ticket',**q)
        x.mark('two_trials_completed_one_head_update')
        x.step(x.total)
        return x.report()


def anchor_limit():
    # Counterexample only, after all SQLite connections to each test replica close.
    with trial('介于05:09和15:31之间') as x:
        x.step(15)
        db = x.job/'trusted/latest.db'
        old,old_response = db.read_bytes(),x.state
        x.step(21)
        current = db.read_bytes()
        try:
            db.write_bytes(old)
            replay = x.run('status')
            check(replay==old_response,'anchor assumption')
            check(replay['ticket']['tick']<x.state['ticket']['tick'],'rollback witness')
            x.refuse('stale_ticket')
        finally:
            db.write_bytes(current)
        x.unchanged()
        x.mark(dict(trusted_storage_reset=True,undetected_by_local_status=[21,15],
                    newest_external_ticket_refused=True))
        x.step(x.total)
        return x.report()


def main():
    tests = {**intact(),'binding':binding(),'scalar_cuts':aborts(),'precommit':interruptions(),
             'ack_loss':ack_lost(),'race':race(),'rollback_counterexample':anchor_limit()}
    counts = Counter()
    for item in tests.values():
        counts.update(item['refusals'])
    result = dict(schema='hepta.hia-clock.cold-restart.v1',dependencies=TREE,
                  pinned_files=len(pins()),mode='synthetic-only',
                  totals={k:sum(x[k] for x in tests.values()) for k in
                          ('workers','frames_compared','state_words_compared','total')},
                  rejections=dict(sorted(counts.items())),tests=tests)
    result['totals'].update(rejected=sum(counts.values()),
        native_calls_compared=[sum(x['calls_compared'][i] for x in tests.values())
                               for i in (0,1)])
    print(json.dumps(result,sort_keys=True,indent=1,ensure_ascii=False))


if __name__=='__main__':
    main()
