"""Limited score access. A receipt outside the carried set can no longer be queried."""
from hashlib import sha256
import json
from pathlib import Path
import sys


def valid(v):
    if not v:
        raise ValueError("invalid review transition")


def read(path,seal):
    body = path.read_bytes()
    valid(sha256(body).hexdigest()==seal)
    return json.loads(body)


class Window:
    def __init__(self,limit):
        valid(type(limit) is int and 0<=limit<=384)
        self.limit = limit
        self.slot = -1
        self.open = set()
        self.boundary = True
        self.roles = []

    def enter(self,slot,actor,n):
        valid(self.boundary and slot==self.slot+1 and slot<=6)
        valid(type(actor) is int and actor in (0,1) and (slot not in (0,3) or actor==1))
        valid(slot!=6 or actor==self.roles[5])
        valid(type(n) is int and 1<=n<=128)
        self.boundary = False
        self.slot = slot
        self.roles.append(actor)
        if slot<=4:
            self.open.update((slot,i) for i in range(n))

    def buy(self,i,j):
        valid(type(i) is int and type(j) is int and not self.boundary)
        valid((i,j) in self.open and self.slot<=4)
        self.open.remove((i,j))
        return 1-self.roles[i]

    def carry(self,items):
        valid(not self.boundary and len(items)<=self.limit and (self.slot<3 or not items))
        valid(all(type(t) is list and len(t)==2 and all(type(v) is int for v in t) for t in items))
        cells = set(map(tuple,items))
        valid(len(cells)==len(items) and cells<=self.open)
        self.boundary = True
        self.open = cells


def serve(folder):
    note = read(Path(__file__).with_name("sharp_feed.json"),
                "bf045d2b9bb217b5ec5d64e003773335ee95d9f1be66818afc9d2f3545201a30")
    visible = read(folder/"arms",note["proposals"])
    answers = read(folder/"gold",note["evaluation"])
    print("ready",flush=True)
    trial,window = -1,None
    for line in sys.stdin:
        message = json.loads(line)
        valid(type(message) is list)
        key,operation,*args = message
        valid(type(key) is int and key>=0)
        if operation=="begin":
            valid(window is None and key==trial+1)
            trial,window = key,Window(*args)
            j,k = divmod(trial%48,6)
            rows,gold,pair = visible[j],answers[j],note["pairs"][k]
            reply = []
        else:
            valid(key==trial and window is not None)
            def score(i,j,r):
                a,y = rows[i][j][pair[r]],gold[i][j]
                den = a.bit_count()+y.bit_count()
                return 20000*(a&y).bit_count()//den if den else 10000
            if operation=="first":
                slot,role = args
                valid(type(slot) is int and 0<=slot<7)
                window.enter(slot,role,len(rows[slot]))
                reply = [score(slot,i,role) for i in range(len(rows[slot]))]
            elif operation=="read":
                a,b = args
                reply = [score(a,b,window.buy(a,b))]
            elif operation=="carry":
                window.carry(*args)
                reply = []
            else:
                valid(not args and window.boundary and (window.slot,operation) in ((3,"unresolved"),(6,"end")))
                window,reply = None,[]
        print(json.dumps([key,operation,reply],separators=(",",":")),flush=True)
    valid(window is None and trial>=0 and trial%48==47)


if __name__=="__main__":
    serve(Path(sys.argv[1]))
