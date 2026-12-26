"""Socketpair tree of standalone interpreters. No other household's fixture is sent through a worker."""
from collections import Counter,defaultdict
import json
from pathlib import Path
from socket import socketpair
import subprocess
import sys

from . import wire as w

check=w.check


def add_stats(target,counts):
    for key,value in counts.items():
        if key.startswith("max_"):
            target[key]=max(target[key],value)
        else:
            target[key]+=value


def combine(all_stats):
    table={}
    for group,info in sorted(all_stats.items()):
        row={}
        frame_count=0
        edges=Counter()
        for direction in ("up","down"):
            summary=Counter()
            for idx,counts in info[direction].items():
                check(counts["total"]==counts["frames"]*w.HEADER.size+counts["payload"])
                edges[idx]+=counts["total"]
                add_stats(summary,counts)
            row[direction]=dict(summary)
            if direction=="up":
                frame_count=summary["frames"]
            elif group!="0/base":
                check(summary["frames"]==frame_count)
        row.update(edges=len(edges),max_edge=max(edges.values()),tx=sum(edges.values()),
                   frames=sum(v.get("frames",0) for v in (row["up"],row["down"])))
        table[group]=row
    return table


class Tree:
    def __init__(self,blocks):
        self.procs={}
        self.links={}
        self.workers={}
        self.raw=sum(len(v) for v in blocks.values())
        check(set(blocks)==set(range(1,w.DEVICES+1)))
        pairs={k:socketpair() for k in blocks}
        try:
            for k in blocks:
                others=[pairs[j][0] for j in w.children(k)]
                fds=[v.fileno() for v in [pairs[k][1],*others]]
                start=[sys.executable,"-B","-S",str(Path(w.__file__).resolve()),str(k),*map(str,fds)]
                job=subprocess.Popen(start,pass_fds=fds,stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE)
                self.procs[k]=job
                job.stdin.write(blocks[k])
                job.stdin.close()
                job.stdin=None
            for k,(left,right) in pairs.items():
                right.close()
                if w.parent(k):
                    left.close()
                else:
                    left.settimeout(120)
                    self.links[k]=w.Link(left,True)
            # Every non-root child replies on its upstream socket first. Its parent reads the
            # synchronization byte before processing any request, making readiness transitive.
            for link in self.links.values():
                check(w.readn(link.channel,1)==b"R")
        except BaseException:
            self.abort()
            raise

    def abort(self):
        for proc in self.procs.values():
            if proc.poll() is None:
                proc.kill()
            proc.wait()
        for link in self.links.values():
            link.channel.close()

    def send(self,cmd,raw):
        return w.roundtrip(0,None,self.links,cmd,raw)

    def finish(self):
        self.send(w.STOP,b"")
        for k,proc in self.procs.items():
            out,err=proc.communicate(timeout=120)
            check(proc.returncode==0 and not err)
            self.workers[k]=json.loads(out)
            check(self.workers[k]["ready"]>=0)
        for link in self.links.values():
            link.channel.close()
        return self.summary()

    def summary(self):
        reports=defaultdict(lambda:defaultdict(dict))
        cpu=Counter()
        top=Counter()
        for k,job in self.workers.items():
            for label,counts in job["up"].items():
                reports[label]["up"][k]=counts
            for idx,part in job["down"].items():
                for label,counts in part.items():
                    reports[label]["down"][int(idx)]=counts
            for label,n in job["cpu"].items():
                cpu[label]+=n
                top[label]=max(top[label],n)
        for k,link in self.links.items():
            for label,counts in link.totals.items():
                reports[label]["down"][k]=counts
        check(sum(v["fixture"] for v in self.workers.values())==self.raw)
        return dict(fixture=self.raw,readiness=w.DEVICES,traffic=combine(reports)),dict(
            setup=sum(v["ready"] for v in self.workers.values()),by_category=cpu,peak_peer_cpu=top)
