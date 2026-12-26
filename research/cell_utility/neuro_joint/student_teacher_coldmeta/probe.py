"""Profile only quoted bytes, or (with stronger scope) deliver individual records with accounting.
All traffic is local. Worker input is the owner's synthetic fixture alone.
"""
from collections import Counter
from pathlib import Path
from socket import socket,socketpair
from struct import Struct
import subprocess
import sys
from time import process_time_ns
import zlib

if __package__:
    from ..student_teacher_treecert import wire as w
else:
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"student_teacher_treecert"))
    import wire as w

check=w.check
IDS=tuple(range(1,w.DEVICES+1))
LENGTH,RECORD=10,11
QUOTE=Struct("<H")
TRACE=Struct("<QQQ")


def path(i,star):
    return 0 if star else w.parent(i)


def subtree(i,star):
    return [k for k in IDS if (not i or i==k or (not star and w.contains(i,k)))]


def quote(owner):
    total=0
    for src in range(3):
        raw=w.GRAM.pack(*owner.bases[src])
        total+=2*w.HEADER.size+min(len(raw),len(zlib.compress(raw,1)))
    check(total<=3*(2*w.HEADER.size+w.GRAM.size))
    return total


class Link(w.Link):
    def emit(self,cmd,raw=b""):
        if cmd[0]==LENGTH:
            # Do not compress the 16-bit quotes or quote bundles.
            flag=w.ANSWER*(self.direction=="up")
            frame=w.HEADER.pack(len(raw),cmd[0],flag,*cmd[1:],0)+raw
            self.channel.sendall(frame)
            self.totals["quote"]["total"]+=len(frame)
        else:
            self.send(cmd,raw)

    def ask(self,cmd):
        self.emit(cmd)
        return self.expect(cmd)

    def expect(self,cmd):
        received,data,mask=self.receive()
        check(received==cmd and mask==0)
        return data

    def charge(self):
        return sum(q["total"] for q in self.totals.values())


def transaction(i,star,local,children,cmd):
    if cmd[0]==LENGTH:
        ids=subtree(i,star)
        scores={i:quote(local)} if i else {}
        for j,link in children.items():
            link.emit(cmd)
        for j,link in children.items():
            body=link.expect(cmd)
            for k,(v,) in zip(subtree(j,star),QUOTE.iter_unpack(body),strict=True):
                check(k not in scores)
                scores[k]=v
        check(sorted(scores)==ids)
        return b"".join(QUOTE.pack(scores[k]) for k in ids)
    check(cmd[0]==RECORD)
    if cmd[5]==i:
        return w.GRAM.pack(*local.bases[cmd[2]])
    target,=[j for j in children if cmd[5] in subtree(j,star)]
    raw=children[target].ask(cmd)
    check(len(raw)==w.GRAM.size)
    return raw


def commands(mode,i,star):
    if mode==LENGTH:
        yield mode,0,0,w.VOID,w.VOID,0,0
    else:
        check(mode==RECORD)
        for k in subtree(i,star):
            for src in range(3):
                yield mode,3*(k-1)+src+1,src,w.VOID,w.VOID,k,0


def worker(i,star,mode,up,others):
    start=process_time_ns()
    owner=w.Owner(i,sys.stdin.buffer.read())
    parent=Link(socket(fileno=up),False)
    kids=[j for j in IDS if path(j,star)==i]
    children={j:Link(socket(fileno=fd),True) for j,fd in zip(kids,others,strict=True)}
    prep=process_time_ns()-start
    start=process_time_ns()
    for cmd in commands(mode,i,star):
        check(parent.expect(cmd)==b"")
        body=transaction(i,star,owner,children,cmd)
        parent.emit(cmd,body)
    total=parent.charge()+sum(link.charge() for link in children.values())
    parent.channel.close()
    for link in children.values():
        link.channel.close()
    sys.stdout.buffer.write(TRACE.pack(total,prep,process_time_ns()-start))


def collect(blocks,star,mode):
    """Excludes boot fixture and diagnostic traces from wire counts. Bill both separately."""
    check(set(blocks)==set(IDS) and mode in (LENGTH,RECORD))
    links={}
    jobs={}
    try:
        for i in IDS:
            j=path(i,star)
            links[i,j],links[j,i]=socketpair()
        for i in IDS:
            fds=[links[i,j].fileno() for j in [path(i,star),*(k for k in IDS if path(k,star)==i)]]
            command=[sys.executable,"-B","-S",str(Path(__file__).resolve()),str(i),
                     str(int(star)),str(mode),*map(str,fds)]
            child=subprocess.Popen(command,pass_fds=fds,stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            jobs[i]=child
            child.stdin.write(blocks[i])
            child.stdin.close()
            child.stdin=None
        channels={}
        for (i,j),ch in links.items():
            if i:
                ch.close()
            else:
                ch.settimeout(90)
                channels[j]=Link(ch,True)
        output={}
        for cmd in commands(mode,0,star):
            raw=transaction(0,star,None,channels,cmd)
            if mode==LENGTH:
                output={j:v for j,(v,) in zip(IDS,QUOTE.iter_unpack(raw),strict=True)}
            else:
                output[cmd[5],cmd[2]]=w.GRAM.unpack(raw)
        total=sum(link.charge() for link in channels.values())
        ticks=Counter()
        for child in jobs.values():
            out,err=child.communicate(timeout=90)
            check(not child.returncode and not err)
            sent,setup,cpu=TRACE.unpack(out)
            total+=sent
            ticks["init"]+=setup
            ticks["query"]+=cpu
        return output,total,ticks
    finally:
        for ch in links.values():
            ch.close()
        for job in jobs.values():
            if job.poll() is None:
                job.kill()
            job.wait()


if __name__=="__main__":
    i,star,mode,up,*others=map(int,sys.argv[1:])
    worker(i,bool(star),mode,up,others)
