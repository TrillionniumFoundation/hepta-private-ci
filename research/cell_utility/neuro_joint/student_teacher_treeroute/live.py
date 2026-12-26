"""Local 25-process experiment, reserving a socketpair for each possible unordered pair."""
from collections import Counter
from itertools import combinations
import json
from pathlib import Path
from socket import socketpair
import subprocess
import sys

from . import dynamic as d

w,check=d.w,d.check
COUNT=w.DEVICES+1


class Live:
    def __init__(self,blocks):
        self.procs={}
        self.channels={}
        self.epochs=[[]]
        self.route=d.ORIGINAL
        pairs={}
        check(set(blocks)==set(d.ORIGINAL))
        try:
            for i,j in combinations(range(COUNT),2):
                pairs[i,j],pairs[j,i]=socketpair()
            for k in range(1,COUNT):
                fds=[pairs[k,j].fileno() for j in range(COUNT) if j!=k]
                start=[sys.executable,"-B","-S",str(Path(d.__file__).resolve()),str(k),*map(str,fds)]
                job=subprocess.Popen(start,pass_fds=fds,stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                self.procs[k]=job
                job.stdin.write(blocks[k])
                job.stdin.close()
                job.stdin=None
            for (i,j),ch in pairs.items():
                if i:
                    ch.close()
                else:
                    ch.settimeout(120)
                    self.channels[j]=ch
            self.connect()
            for link in self.links.values():
                check(w.readn(link.channel,1)==b"R")
        except BaseException:
            self.abort()
            raise

    def connect(self):
        _,self.links=d.adjacent(0,self.route,self.channels,self.epochs[-1])

    def abort(self):
        for proc in self.procs.values():
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        for ch in self.channels.values():
            ch.close()

    def move(self,route):
        d.valid(route)
        cmd=(d.MOVE,len(self.epochs),0,w.VOID,w.VOID,0,0)
        check(d.handover(0,self.links,cmd,bytes(route))==w.FULL)
        self.epochs.append([])
        self.route=tuple(route)
        self.connect()

    def read(self,version,change,owner):
        src,slot,donor=change
        target=0 if slot==w.VOID else self.route.index(owner)+1
        cmd=(w.CACHED,version,src,slot,donor,target,0)
        status,values,mask=w.roundtrip(0,None,self.links,cmd,b"")
        check(status=="ok")
        return values

    def finish(self):
        w.roundtrip(0,None,self.links,w.STOP,b"")
        output={0:self.epochs}
        times=Counter()
        for k,proc in self.procs.items():
            raw,err=proc.communicate(timeout=120)
            check(proc.returncode==0 and not err)
            data=json.loads(raw)
            output[k]=data["logs"]
            times["init"]+=data["init"]
            times.update(data["cpu"])
        for ch in self.channels.values():
            ch.close()
        return output,times
