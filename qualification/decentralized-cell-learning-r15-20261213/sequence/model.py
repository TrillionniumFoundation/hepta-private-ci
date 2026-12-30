"""Free rollout on public simulated symbols. No tool client, online API or account data."""
from collections import defaultdict,Counter
import sys,os,json,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]/'decentralized-cell-learning-r13-20261212'
sys.path[:0]=[str(ROOT/'wsp'),str(ROOT/'organic')]
import dynamic as w
import data as r
from data import np,N,obs,ep,gold,ordered
TOOLS=[
    '',
    'book_reservation',
    'calculate',
    'cancel_pending_order',
    'cancel_reservation',
    'exchange_delivered_order_items',
    'find_user_id_by_email',
    'find_user_id_by_name_zip',
    'get_flight_status',
    'get_order_details',
    'get_product_details',
    'get_reservation_details',
    'get_user_details',
    'list_all_airports',
    'list_all_product_types',
    'modify_pending_order_address',
    'modify_pending_order_items',
    'modify_pending_order_payment',
    'modify_user_address',
    'return_delivered_order_items',
    'search_direct_flight',
    'search_onestop_flight',
    'send_certificate',
    'transfer_to_human_agents',
    'update_reservation_baggages',
    'update_reservation_flights',
    'update_reservation_passengers',
]
CODE=[r.inverse.get(a,'?') for a in TOOLS]
seq=[tuple(TOOLS.index(a) for a,_ in y) for y in gold]
assert len(TOOLS)==27 and np.array_equal(w.X,r.binary)
assert np.array_equal(w.y,[s[0] if s else 0 for s in seq])
for a,b in [(r.g,w.owner),(r.t,w.source),(r.k,w.fold),(r.raw,w.prefix)]:
    assert np.array_equal(np.unique(a,return_inverse=True)[1],b)
base=np.column_stack([r.expanded,np.ones(N)])
E=np.eye(27)
COUNT='UORPH'
LIMIT=48
assert max(map(len,gold))<LIMIT

class Memory:
    def __init__(self,domain):
        self.dom='O' if domain=='retail' else 'R'
        self.st={}

    def start(self,idx):
        _,self.now,self.seen,self.table,self.bit=obs[idx]
        self.used=defaultdict(set)
        self.past=[]

    def items(self,k):
        def slots(letter):
            return ordered(self.now.get(letter,[])+self.seen.get(letter,[])+self.st.get(letter,[]))
        if k in 'LB':return [0]
        if k=='H':
            return self.st.get('pairs') or [(a,b) for a in slots('H') for b in slots('D')]
        return slots('O' if k=='C' else 'R' if k=='D' else k)

    def enter(self,token,teacher=None):
        """Read a single simulated result only after the next action is chosen."""
        self.past.append(token)
        k=CODE[token]
        if k=='?':return [TOOLS[token],None]
        vs=self.items(k)
        if teacher is not None:
            v=teacher[0] if k=='C' else tuple(teacher) if k=='H' else teacher
            if v not in vs:return [TOOLS[token],None]
        else:
            v=next((v for v in vs if v not in self.used[k]),None)
        if v is None:return [TOOLS[token],None]
        self.used[k].add(v)
        arg=[v,self.bit] if k=='C' else list(v) if k=='H' else v
        def put(a,vs):self.st[a]=ordered(vs+self.st.get(a,[]))
        reply=self.table.get(str(v)) if k in 'NEUOR' else None
        if reply is not None:
            if k in 'NE':put('U',[reply])
            if k=='U':put(self.dom,reply)
            if k in 'OR':
                put('U',[reply[0]])
                if k=='O':put('P',reply[1])
                else:put('pairs',[tuple(x) for x in reply[1]])
        return [TOOLS[token],arg]

    def context(self):
        n=len(self.past)
        b=[n>=z for z in (2,3,4,5,6,7,8,12,16)]
        for k in COUNT:
            free=sum(a not in self.used[k] for a in self.items(k))
            b.extend(free>=i for i in (1,2,3,4,5))
            b.extend(len(self.used[k])>=i for i in (1,2,3))
        return np.concatenate([E[self.past[0]],E[self.past[-2] if n>1 else 0],b])

def windows(rows):
    ok=np.zeros(N,bool)
    ok[rows]=True
    for domain,_,_,_,_,start,n,_ in ep:
        if not ok[start:start+n].any():continue
        mem=Memory(domain)
        for j in range(start,start+n):
            if not ok[j]:
                mem=Memory(domain)
                continue
            mem.start(j)
            yield j,mem

def fit(rows):
    branches=defaultdict(list)
    for j,m in windows(rows):
        y=seq[j]
        for i,t in enumerate(y):
            m.enter(t,gold[j][i][1])
            branches[t].append((j,m.context(),y[i+1] if i+1<len(y) else 0))
    models={}
    for t,records in branches.items():
        ids,c,targets=zip(*records)
        labels=E[list(targets)]
        b=base[list(ids)]
        f=np.column_stack((b,c))
        models[t]=(labels.sum(0),w.ridge(b.T@b,b.T@labels),w.ridge(f.T@f,f.T@labels))
    return models

def predict(rows,first,models,kind):
    result={}
    for j,m in windows(rows):
        t=int(first[j])
        calls=[]
        while t and len(calls)<LIMIT:
            calls.append(m.enter(t))
            if kind=='once' or t not in models:break
            counts,local,full=models[t]
            if kind=='markov':
                t=int(counts.argmax())
            elif kind=='local':
                t=int((base[j]@local).argmax())
            else:
                t=int((np.concatenate((base[j],m.context()))@full).argmax())
        result[j]=calls
    return result
