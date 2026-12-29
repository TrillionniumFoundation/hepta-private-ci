"""Finite concurrent compare-and-store and interrupted process tests in private disposable directories."""
import argparse
from collections import Counter
import contextlib
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile

from prepare import HERE,profile
from witness import raw,tag,record,request,enroll,compare,load,need,sha256

CUTS=('locked','partial','synced','linked','durable')


def challenge(x):
    return tag(['offline-local',x])


def run_code():
    return (HERE/'witness.py').read_text()+'''
import sys
case=json.loads(sys.stdin.readline())
def stop(name):
    if name==case['stop']:
        print(name,flush=True)
        need(sys.stdin.readline()=='go\\n','failed gate')
stop('start')
print(raw(compare(Path(case['where']),case['profile'],case['session'],case['query'],stop)).decode(),flush=True)
'''


def child(where,p,session,q,stop):
    pr=subprocess.Popen([sys.executable,'-I','-B','-c',run_code()],stdin=subprocess.PIPE,
                       stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    fields=dict(where=str(where),profile=p,session=session,query=q,stop=stop)
    pr.stdin.write(raw(fields).decode()+'\n')
    pr.stdin.flush()
    return pr


def marker(proc,expected):
    with selectors.DefaultSelector() as wait:
        wait.register(proc.stdout,selectors.EVENT_READ)
        need(wait.select(20),'barrier timeout')
    line=proc.stdout.readline().strip()
    need(line==expected,(expected,line[:100]))


def finish(proc):
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)
    for stream in [proc.stdin,proc.stdout,proc.stderr]:
        if stream and not stream.closed:
            stream.close()


def verify(p,session,q,r):
    proposed=q['candidate']['ticket']
    winner=r['ticket']
    need(r['status'] in (('stored','already') if proposed==winner else ('conflict',)),'client status')
    expected=dict(stream=p['stream'],seq=9,session=session,ticket=winner,challenge=q['challenge'],
                  tip=tag(record(p,session,winner)),query=tag(q),status=r['status'])
    need(raw(r)==raw(expected),'observed conflict must refer to same winner')


def contention(root,p,n,round_id,same):
    with tempfile.TemporaryDirectory(dir=root) as temp, contextlib.ExitStack() as stack:
        where=Path(temp)/'witness'
        session=challenge([round_id,'race',same])
        enroll(where,p,session)
        queries=[]; workers=[]
        for j in range(n):
            ticket=challenge([session,0 if same else j])
            q=request(p,session,ticket,challenge(['race',round_id,j]))
            pr=child(where,p,session,q,'start')
            stack.callback(finish,pr)
            queries.append(q)
            workers.append(pr)
        for pr in workers:
            marker(pr,'start')
        for pr in workers:
            pr.stdin.write('go\n')
            pr.stdin.flush()
        statuses=Counter()
        for pr,q in zip(workers,queries,strict=True):
            out,err=pr.communicate(timeout=30)
            need(not err and pr.returncode==0,'process')
            r=json.loads(out)
            verify(p,session,q,r)
            need(r['tip']==tag(load(where/'9.json')),'same slot')
            statuses[r['status']]+=1
        need(statuses==dict(stored=1,**{'already' if same else 'conflict':n-1}),'one commit')
        return dict(kind='duplicate' if same else 'distinct',processes=n,**dict(sorted(statuses.items())))


def crash(root,p,k):
    with tempfile.TemporaryDirectory(dir=root) as temp:
        where=Path(temp)/'witness'
        session=challenge(['cut',k])
        enroll(where,p,session)
        q=request(p,session,challenge('first'),challenge('sent'))
        proc=child(where,p,session,q,k)
        try:
            marker(proc,k)
            proc.kill()
            need(proc.wait(timeout=12)==-signal.SIGKILL,'no signal')
        finally:
            finish(proc)
        temp_files=list(where.glob('.private-*'))
        visible=(where/'9.json').exists()
        lengths=[f.stat().st_size for f in temp_files]
        rerequest=request(p,session,q['candidate']['ticket'],challenge('retry'))
        second=child(where,p,session,rerequest,'never')
        try:
            out,err=second.communicate(timeout=25)
            need(not err and second.returncode==0,'new process')
            retry=json.loads(out)
        finally:
            finish(second)
        verify(p,session,rerequest,retry)
        need(visible==(k in ('linked','durable')) and retry['status']==('already' if visible else 'stored'),
             'recovery state')
        rev=compare(where,p,session,request(p,session,challenge('second'),challenge('different')))
        need(rev['status']=='conflict' and rev['tip']==retry['tip'],'cannot replace after retry')
        return dict(stage=k,exit=-9,visible=visible,private_lengths=lengths,
                    retry=retry['status'],subsequent=rev['status'])


def torn(root,p):
    outcomes=[]
    for slot in ('8.json','9.json'):
        for mode in ('empty','short','extended','different'):
            with tempfile.TemporaryDirectory(dir=root) as temp:
                where=Path(temp)/'witness'
                s=challenge([slot,mode])
                enroll(where,p,s)
                q=request(p,s,challenge('ticket'),challenge('open'))
                compare(where,p,s,q)
                f=where/slot
                prior=f.read_bytes()
                altered={'empty':b'','short':prior[:-1],'extended':prior+b'X',
                         'different':raw(record(p,challenge('different'),q['candidate']['ticket']))}
                f.write_bytes(altered[mode])
                def snap():
                    return {k.name:(k.read_bytes(),k.stat().st_mtime_ns) for k in where.iterdir()}
                old=snap()
                try:
                    compare(where,p,s,q)
                except (OSError,ValueError,KeyError,TypeError):
                    need(old==snap(),'unexpected repair')
                    outcomes.append([slot,mode,'halt'])
                else:
                    raise ValueError('invalid bytes accepted')
    return outcomes


def evaluate(root):
    p=profile()
    return dict(scope=tag(p),signal=[crash(root,p,k) for k in CUTS],
                races=[contention(root,p,8,i,same) for i in range(4) for same in (True,False)],
                invalid=torn(root,p),machine_power_loss_tested=False,
                state='single external ledger under an exclusive file lock')


if __name__=='__main__':
    print(json.dumps(evaluate(Path.cwd()),indent=2))
