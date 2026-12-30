"""Offline Android 14 JVM experiment. Emits aggregate proofs, never existing device data."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import random
import select
import subprocess
import sys
import tempfile
import time
from mobile_next_runtime import check,offline,deps,compile_ui,launch,HERE
from mobile_next_model import Model,digest,canonical

SEED=2039157
MODES=('normal','redirect','zero_head','partial','duplicate')
STATIONS=('Cedar Point','Hill Depot','Alpine Lake','Ocean Park','Maple Grove','Lunar Field')


def seal():
    data=(HERE/'mobile_next_frozen.sha256').read_bytes()
    for row in data.decode().splitlines():
        pin,name=row.split('  ')
        check(name.startswith('mobile_next_') and Path(name).name==name and
              digest((HERE/name).read_bytes())==pin,'source '+name)
    return digest(data)


class Worker:
    def __init__(self,folder,role,repo,cp):
        self.p=launch(folder,role,repo,cp)
        self.pending=b''
        self.lines=[]
        self.count=Counter()

    def reply(self,cmd=None,limit=120):
        if cmd:
            self.p.stdin.write((cmd+'\n').encode('ascii'))
            self.count[cmd.split()[0]]+=1
        deadline=time.monotonic()+limit
        while True:
            if b'\n' not in self.pending:
                timeout=deadline-time.monotonic()
                check(timeout>0 and select.select([self.p.stdout],[],[],timeout)[0],'JVM timeout')
                chunk=os.read(self.p.stdout.fileno(),8192)
                check(chunk,'JVM stopped')
                self.pending+=chunk
                check(len(self.pending)<65536,'large response')
                continue
            head,self.pending=self.pending.split(b'\n',1)
            if head.startswith(b'MOBILE '):
                return head[7:].decode('ascii')
            self.lines.append(head[:160])
            self.lines=self.lines[-8:]

    def open(self,n):
        return json.loads(self.reply(f'open {n:02}'))

    def close(self):
        check(self.reply('close')=='closed','lifecycle closure')

    def end(self):
        try:
            data=self.p.communicate(b'quit\n',timeout=100)[0]
            check(self.p.returncode==0 and b'OK (1 test)' in data,'JUnit exit')
        finally:
            if self.p.poll() is None:
                self.p.kill()
                self.p.wait()


def bytes_of(rows):
    return ''.join('\t'.join(map(str,r))+'\n' for r in rows).encode('ascii')


def fixture(seed,case,mode):
    rng=random.Random(seed+31*case)
    names=list(STATIONS)
    rng.shuffle(names)
    i=names.index(STATIONS[case])
    j=names.index(STATIONS[(case+1)%6])
    if mode=='duplicate':
        names[j]=names[i]
    rows=[[n,rng.randrange(1,80),rng.randrange(1,35),0] for n in names]
    rows[j][1]=rows[i][1]
    return rows,i,j,rng.randrange(120,350)


def update(rows,index,value):
    saved=[[label,value if i==index else a,b,a] for i,(label,a,b,_) in enumerate(rows)]
    return saved


def total(rows):
    return sum(r[1]+r[2] for r in rows)


def check_screen(nodes,rows,edited):
    check(len(nodes)==8 and [n['label'] for n in nodes[6:]]==['Save','Undo'],'screen structure')
    for n,r in zip(nodes[:6],rows,strict=True):
        check(n['kind']=='EditText' and n['enabled']!=edited and
              (n['label'],n['stock'],n['reserve'],n['sum'])==(r[0],r[1],r[2],r[1]+r[2]),'screen values')
    check(nodes[6]['enabled']!=edited and nodes[7]['enabled']==edited,'button states')


def disk(site,expected):
    raw=site.read_bytes()
    check(raw==bytes_of(expected) and not list(site.parent.glob(site.name+'.*')),'disk state or residue')
    return digest(raw)


def audit(n,site,expected,worker,edited):
    view=worker.open(n)
    check_screen(view,expected,edited)
    return view,dict(file=disk(site,expected),screen=digest(canonical(view)),sum=sum(v['sum'] for v in view[:6]))


def one(folder,workers,model,n,case,mode,seed,log):
    writer,reader=workers
    rows,i,j,value=fixture(seed,case,mode)
    site=folder/f'stock{n:02}.tsv'
    with site.open('xb') as f:
        f.write(bytes_of(rows))
    screen,log['start']=audit(n,site,rows,writer,False)
    wanted=rows[i][0]
    phrase={'redirect':rows[j][0],'partial':wanted.split()[0]+' Annex'}.get(mode,wanted)
    index,log['edit']=model.choose(screen,3,phrase,mode=='zero_head')
    if mode in ('zero_head','partial','duplicate'):
        expected={'zero_head':'zero_head','partial':'field_gate','duplicate':'ambiguous_or_low'}[mode]
        check(index<0 and log['edit']['why']==expected,'refusal condition')
        if mode!='zero_head':
            check(log['edit']['old']>=0,'no baseline false proposal')
        writer.close()
        _,log['verified']=audit(n,site,rows,reader,False)
        reader.close()
        check(log['start']==log['verified'],'changed during refusal')
        log['stopped']=True
        return
    check(0<=index<6,'missing field')
    typed=json.loads(writer.reply(f'enter {index} {value}'))
    check([v['stock'] for v in typed[:6]]==[value if k==index else r[1] for k,r in enumerate(rows)] and
          disk(site,rows)==log['start']['file'],'input or premature persistence')
    button,log['save']=model.choose(typed,2,'Save')
    check(button==6 and writer.reply(f'tap {button}')=='written 1','save callback')
    writer.close()
    planned=update(rows,i,value)
    actual=update(rows,j if mode=='redirect' else i,value)
    reopened,log['saved']=audit(n,site,actual,reader,True)
    observed=reopened[i]['sum']
    target=planned[i][1]+planned[i][2]
    check(log['saved']['sum']==total(planned) and (observed==target)==(actual==planned) and
          (actual==planned)==(mode=='normal'),'redirect diagnosis')
    log['match']=observed==target
    log['intended']=digest(bytes_of(planned))
    key=(case//2+1,1,case%2+1)
    ack,log['receipt']=model.observe(key,observed,target)
    acklink=digest(canonical([log['saved'],log['receipt']]))
    undo,log['undo']=model.choose(reopened,2,'Undo')
    check(undo==7 and reader.reply(f'tap {undo}')=='written 1','restore callback')
    reader.close()
    restored,log['restored']=audit(n,site,rows,writer,False)
    check(log['restored']==log['start'] and log['saved']!=log['restored'],'restore observation')
    retry,log['again']=model.choose(restored,2,'Undo')
    check(retry<0 and log['again']['old']==7 and log['again']['gate'][2]==0,'disabled replay')
    writer.close()
    check(disk(site,rows)==log['start']['file'],'replay changed content')
    _,log['withdrawn']=model.observe(key,None,None,previous=ack)
    log['chain']=digest(canonical([acklink,log['restored'],log['withdrawn']]))
    log['stopped']=False


def run(src,dependencies,dev=False):
    offline()
    lock=None if dev else seal()
    seed=8301 if dev else SEED
    cp=deps(dependencies)
    results=[]
    workers=[]
    errors=[]
    info={}
    begin=time.monotonic()
    with tempfile.TemporaryDirectory(prefix='mobile-next-') as d:
        folder=Path(d)
        try:
            compile_ui(folder,cp)
            for role in ('first','second'):
                workers.append(Worker(folder,role,dependencies,cp))
            check(workers[0].p.pid!=workers[1].p.pid,'process independence')
            model=Model(src,folder)
            info=model.info
            for worker in workers:
                check(worker.reply(limit=450)=='ready 34','API level')
            print('Ready',file=sys.stderr,flush=True)
            for case in range(1 if dev else 6):
                for mode in MODES:
                    log=dict(mode=mode,case=case,completed=False)
                    results.append(log)
                    try:
                        one(folder,workers,model,len(results)-1,case,mode,seed,log)
                        log['completed']=True
                    except Exception as e:
                        log['error']=type(e).__name__
                        if type(e) is ValueError:
                            log['detail']=str(e)[:100]
                        raise
                    print(case,mode,'ok',file=sys.stderr,flush=True)
        except Exception as e:
            errors.append(type(e).__name__+((' '+str(e)[:100]) if type(e) is ValueError else ''))
            if dev:
                for worker in workers:
                    print(worker.lines,file=sys.stderr)
        finally:
            for worker in workers:
                try:
                    worker.end()
                except Exception as e:
                    errors.append('exit '+type(e).__name__)
    for k in range(len(results),len(MODES)*(1 if dev else 6)):
        results.append(dict(case=k//len(MODES),mode=MODES[k%len(MODES)],completed=False,error='skipped_after_fault'))
    return dict(schema='hepta.android34.jvm.v1',seed=seed,dev=dev,lock=lock,model=info,
                errors=errors,roles=[dict(w.count) for w in workers],plans=results,
                elapsed=round(time.monotonic()-begin,2),external_devices=0,production=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('deps',type=Path)
    p.add_argument('--dev',action='store_true')
    args=p.parse_args()
    print(json.dumps(run(args.src,args.deps,args.dev),sort_keys=True,separators=(',',':'),allow_nan=False))
