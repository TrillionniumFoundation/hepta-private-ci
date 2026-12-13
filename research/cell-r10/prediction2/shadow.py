"""Dominating releases funded solely by improvement over a causal shadow policy."""
import csv
import itertools
import json
import replay as q


class Pair:
    def __init__(self, k):
        self.k = k
        self.book = [q.Ledger(k) for _ in range(3)]
        self.extra = 0
        self.cost = 0

    def __getattr__(self,name):
        return getattr(self.book[0],name)

    def compare(self):
        ref,wide,bank = self.book
        for act in [wide,bank]:
            assert act.n==ref.n and act.review<=ref.review
            assert act.err<=ref.err and act.cost<=ref.cost
        assert wide.pending==ref.pending and wide.hold==ref.hold
        assert bank.pending-ref.pending == self.extra >= 0
        assert bank.hold-ref.hold + 50*self.extra == self.cost
        assert bank.err + self.extra <= ref.err
        assert bank.cost + self.cost <= ref.cost

    def reserve(self, r, s):
        ref,wide,bank = self.book
        old = ref.reserve(r,s)
        if old[0] is None:
            frozen = None
        else:
            frozen = q.ceiling(q.price(r,s),s)
            assert r<=frozen<s and q.price(frozen,s)==q.price(r,s)
        active = frozen
        if frozen is None and r is not None and bank.err + self.extra < ref.err:
            w = q.price(min(r,s-1),s)
            if bank.cost + self.cost + 9000+w <= ref.cost:
                active = q.ceiling(w,s)
                self.extra += 1
                self.cost += 9000+w
        for ledger,new in [(wide,frozen),(bank,active)]:
            assert ledger.reserve(new,s)==(new,False)
        self.compare()
        return old,(frozen,old[1]),(active,old[1] and active is None)

    def resolve(self,orders,s,err,in_horizon=True):
        if orders[0][0] is None and orders[2][0] is not None:
            self.extra -= 1
            self.cost -= 9000+q.price(orders[2][0],s)
        for ledger,order in zip(self.book,orders):
            ledger.resolve(order,s,err,in_horizon)
        self.compare()


def replay(rows,h,d):
    data = dict(rows)
    state = q.Panel(h,d)
    state.ledgers = {(k,0):Pair(k) for k in [0,1,3,10]}
    for t in range(max(data)+d+1):
        state.resolve(t-d,data.get(t-d))
        if t>=77:
            state.issue(t)
    # Tail settlement uses the same end-of-stream release convention.
    for u in sorted(state.wait):
        state.resolve(u,None,False)
    for (k,_),pair in state.ledgers.items():
        assert pair.extra==pair.cost==0
        for name,v in zip(['max96','shadow','bank'],pair.book):
            assert v.hold==v.pending==0
            yield [h,d,k,name,v.n,v.err,0,v.review,v.forced,v.width,v.cost,
                   state.ref,state.point,v.peak,int(v.n-v.review+10*k-10*v.err<9)]


def main():
    q.verify_files(q.ROOT,'phase1.sha256')
    q.verify_files(q.SOURCE,'inputs.sha256')
    with (q.SOURCE/'selective.csv').open() as f:
        base = iter(list(csv.reader(f))[1:])
    rows = []
    for tag in q.TAGS:
        for i,(_,seq) in enumerate(sorted(json.loads((q.SOURCE/(tag+'.json')).read_text()).items())):
            for h,d in itertools.product([1,6,24],[0,6]):
                for r in replay(seq,h,d):
                    row = [tag,i]+r
                    if r[3]=='max96':
                        assert list(map(str,row[:5]+row[6:]))==next(base)
                    rows.append(row)
        print(tag,len(rows),flush=True)
    assert len(rows)==420*12 and not list(base)
    with (q.ROOT/'shadow.csv').open('w') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow(q.HEAD)
        w.writerows(rows)


if __name__=='__main__':
    main()
