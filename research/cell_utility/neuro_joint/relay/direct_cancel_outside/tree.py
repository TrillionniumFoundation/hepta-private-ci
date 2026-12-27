"""Cumulative count replacement. Delivery diagnostics are downstream-only."""
from collections import Counter
from ..direct_repeated.study import check
from ..direct_cancel_graph.edges import transfer,merge,summarize,CELLS
from ..direct_cancel_sync.transport import INTERVALS


MODES = ("partial","strict")
FORMS = ("tree","star")


def failures(s):
    return ("ok","first7","off7")+tuple(f"off{i}" for i in (range(1,7) if s==8 else ()))


LINKS = tuple((g,s,f,m) for s in INTERVALS for g in FORMS for f in failures(s) for m in MODES)


def blocked(f,e):
    return None if f=="ok" or f=="first7" and e!=1 else int(f[-1])


def parent(i,form):
    return 0 if form=="star" else (i-1)//2


def subtree(i,form):
    if i==0:
        return set(CELLS)
    if form=="star":
        return {i}
    inside = {i}
    for node in CELLS[1:]:
        if (node-1)//2 in inside:
            inside.add(node)
    return inside


class Network:
    def __init__(self,form,s,fault,mode):
        self.form,self.s,self.fault,self.mode = form,s,fault,mode
        self.last = [summarize({}) for i in CELLS]
        self.remote = [summarize({}) for i in CELLS]
        self.bill = Counter()
        self.load = [0]*8
        self.children = [[i for i in CELLS[1:] if parent(i,form)==j] for j in CELLS]

    def give(self,table,src,dst,stamp):
        if table is None:
            n = 4
            data = None
            self.bill["timeouts"] += 1
        else:
            data,n = transfer(table,stamp)
            check(n==46,"complete")
            self.bill["replies"] += 1
        self.bill["wire"] += n
        self.load[src] += n
        self.load[dst] += n
        return data

    def apply(self,epoch,own):
        fail = blocked(self.fault,epoch)
        changed = self.mode=="partial"
        self.bill["epochs"] += 1
        complete = [True]*8
        for i in reversed(CELLS[1:]):
            j = parent(i,self.form)
            row = merge([own[i]]+[self.last[k] for k in self.children[i]])
            frame = None if i==fail or not complete[i] and not changed else row
            answer = self.give(frame,i,j,epoch*16+i)
            if answer is not None:
                self.last[i] = answer
            else:
                complete[j] = False
        if not changed and not complete[0]:
            self.bill["lost"] += 1
            return
        outside = [summarize({}) for i in CELLS]
        for j in CELLS:
            kids = self.children[j]
            self.remote[j] = merge([outside[j]]+[self.last[k] for k in kids])
            for child in kids:
                frame = merge([outside[j],own[j]]+[self.last[k] for k in kids if k!=child])
                outside[child] = self.give(frame,j,child,epoch*16+8+child)
        self.bill["applied"] += 1

    def finish(self):
        check(sum(self.load)==2*self.bill["wire"],"traffic")
        check(46*self.bill["replies"]+4*self.bill["timeouts"]==self.bill["wire"],"bill")
        return dict(self.bill,load=self.load)


class Diagnostic:
    def __init__(self,link):
        self.link = link
        self.origins = [[0]*8 for _ in CELLS]
        self.ledger = Counter()

    def check(self,epoch,history):
        link = self.link
        cut = blocked(link.fault,epoch)
        missing = subtree(cut,link.form) if cut else set()
        for i in CELLS:
            donors = []
            for j in CELLS:
                if i==j:
                    continue
                delayed = bool(cut) and (link.mode=="strict" or (j in missing and i not in missing))
                if not delayed:
                    self.origins[i][j] = epoch
                origin = self.origins[i][j]
                check(0<=origin<=epoch,"epoch")
                donors.append(history[origin][j])
                self.ledger["source_slots"] += 1
                self.ledger["late_slots"] += int(origin<epoch)
                self.ledger["changed_slots"] += int(history[origin][j]!=history[epoch][j])
                self.ledger["max_age"] = max(self.ledger["max_age"],epoch-origin)
            check(merge(donors)==link.remote[i],"independent source ledger")
