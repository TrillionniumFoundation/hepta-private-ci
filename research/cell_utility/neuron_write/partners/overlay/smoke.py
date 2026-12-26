"""One foreign success and one miss per caller, followed by complete registration turnover."""
from ..policy import SIZE
from ...scope.registry import Request,scope_table
from ...context.boundary import Clause
from ...directory.routing import ACK,resolve,need
from .live import start,read,group


def gate(i,version):
    title = "item"+str(i)
    t = "{} alpha "+str(version)
    row = Request(i,t.replace("{}",title),t,title,"mock",10,12)
    return Clause([row],scope_table({t:["mock"]}))


def loss():
    i,tag,seq = 0,2,1
    plan = {1:tag}
    pkt = ACK.pack(seq,i,1,tag,1,0)
    need(resolve(seq,i,plan,[pkt])=={1:(1,32)})
    for replies in ([],[ACK.pack(seq,i,1,tag-1,1,0)],[ACK.pack(seq+1,i,1,tag,1,0)]):
        try:
            resolve(seq,i,plan,replies)
        except ValueError:
            continue
        raise ArithmeticError("unacknowledged route")


def run():
    loss()
    with start() as ports:
        for v in (1,2):
            for i,p in enumerate(ports):
                name = "item"+str((i+23)%SIZE)+" alpha "
                p.send((v,gate(i,v),[(2*i,name+str(v)),(2*i+1,name+str(v-1))]))
            evidence = [read(p) for p in ports]
            for i,x in enumerate(evidence):
                need(x["rows"]=={2*i:{(i+23)%SIZE:(2,32*((i+23)%SIZE))},2*i+1:{}})
            need(group(evidence,"sent")==group(evidence,"received"))
            print(v,group(evidence,"sent"),flush=True)


if __name__=="__main__":
    run()
