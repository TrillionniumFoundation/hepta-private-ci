"""Root control uses only scalar branch totals. Cold responses are kept for audit."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from socket import socketpair
import subprocess
import sys

from . import peer as p

w,check=p.w,p.check


def run(blocks):
    logs={0:[]}
    ledger=[]
    answered=[]
    jobs={}
    links={}
    cpu=Counter()
    try:
        for i,j in combinations((0,*p.IDS),2):
            links[i,j],links[j,i]=socketpair()
        for i in p.IDS:
            fds=[links[i,j].fileno() for j in (0,*p.IDS) if j!=i]
            command=[sys.executable,"-B","-S",str(Path(p.__file__).resolve()),str(i),*map(str,fds)]
            task=subprocess.Popen(command,pass_fds=fds,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE)
            jobs[i]=task
            task.stdin.write(blocks[i])
            task.stdin.close()
            task.stdin=None
        channels={}
        for (i,j),ch in links.items():
            if not i:
                ch.settimeout(90)
                channels[j]=ch
            else:
                ch.close()
        _,_,kids=p.setup(0,p.ZERO,channels,logs[0],None)
        for link in kids.values():
            check(w.readn(link.channel,1)==b"R")
        active=p.ZERO
        epoch=0
        def visit(choice,survey):
            nonlocal kids,active,epoch
            if choice!=active:
                epoch+=1
                cmd=(p.MOVE,epoch,0,w.VOID,w.VOID,0,0)
                mask,new=p.move(0,kids,cmd,p.encode(choice))
                check(mask==w.FULL and new==choice)
                _,_,kids=p.setup(0,choice,channels,logs[0],None)
                active=choice
            for src in range(3):
                cmd=(w.CACHED,len(answered)+1,src,w.VOID,w.VOID,0,0)
                status,values,mask=w.roundtrip(0,None,kids,cmd,b"")
                check(mask==w.FULL and status=="ok")
                answered.append(values)
            if survey:
                cmd=(p.POLL,len(answered)//3,0,w.VOID,w.VOID,0,0)
                data,_=p.poll(0,kids,cmd,None)
                ledger.append(tuple(i for i, in p.WORD.iter_unpack(data)))
        for choice in p.ROUNDS:
            visit(choice,True)
        selected=choose(ledger)
        visit(selected,False)
        visit(p.ZERO,False)
        w.roundtrip(0,None,kids,w.STOP,b"")
        for i,task in jobs.items():
            raw,err=task.communicate(timeout=90)
            check(not task.returncode and not err)
            info=json.loads(raw)
            logs[i]=info["log"]
            cpu.update(info["ticks"])
        return ledger,selected,answered,logs,cpu
    finally:
        for ch in links.values():
            ch.close()
        for task in jobs.values():
            if task.poll() is None:
                task.kill()
            task.wait()


def prices(ledger):
    data=[{} for _ in p.SITES]
    for choice,row in zip(p.ROUNDS,ledger,strict=True):
        for k,v,table in zip(choice,row,data,strict=True):
            check(0<v<=45060 and table.setdefault(k,v)==v)
    check(all(set(table)==set(range(n)) for table,n in zip(data,p.LIMIT,strict=True)))
    return data


def choose(ledger):
    return tuple(min(row,key=lambda i:(row[i],i)) for row in prices(ledger))
