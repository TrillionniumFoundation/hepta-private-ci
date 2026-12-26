from itertools import product
from unittest import TestCase
from ..direct_flight_meter.codec import narrow
from ..direct_flight_carry.codec import prefix
from ..direct_flight_witness.price import SLOTS
from .envelope import reserve,after,maximum,Counter,MODES


def cost(c,rows):
    codec = narrow if c == 4 else prefix
    bids = {k for d in rows for k in d}
    settled = {k:min(d[k] for d in rows if k in d) for k in bids}
    k = 0
    for row in rows[1:]:
        answer = {i:v for i,v in settled.items() if row.get(i,1 << 32) > v}
        k += len(codec(row))+len(codec(answer))
    return settled,k


def witness(c,mask,s,room):
    rows = [{} for _ in range(8)]
    for k,i in enumerate(sorted(mask)):
        if k < s:
            rows[i] = {k:0}
        elif s and room:
            rows[i] = {0:1}
    options = [cost(c,rows)[1]]
    if s and not room:
        for i in sorted(mask)[s:]:
            rows[i] = {0:0}
            options.append(cost(c,rows)[1])
    return max(options)


def brute(c,mask,old,slots):
    options = [None]+[(k,v) for k in range(slots) for v in range(old[k])]
    out = {}
    for choices in product(options,repeat=len(mask)):
        rows = [{} for _ in range(8)]
        for i,arg in zip(sorted(mask),choices,strict=True):
            if arg is not None:
                rows[i] = {arg[0]:arg[1]}
        settled,amount = cost(c,rows)
        key = tuple(sorted(settled.items()))
        out[key] = max(out.get(key,0),amount)
    return out


class Sharp(TestCase):
    def test_attainment(self):
        for c in (4,6):
            for x in range(256):
                mask = {i for i in range(8) if x >> i & 1}
                for s in range(len(mask)+1):
                    for room in (0,1):
                        self.assertEqual(witness(c,mask,s,room),maximum(c,len(mask),int(0 in mask),s,room))

    def test_enumeration(self):
        for c in (4,6):
            for mask in ({0,1,2,3},{1,2,3,4}):
                for old in ((0,0,0),(1,1,1),(1,2,3),(2,2,2)):
                    world = dict(enumerate(old+(0,)*(SLOTS-len(old))))
                    cases = brute(c,mask,world,len(old))
                    self.assertEqual(reserve(c,mask,world),max(cases.values()))
                    for key,amount in cases.items():
                        self.assertEqual(after(c,mask,world,world|dict(key)),amount)

    def test_counter(self):
        for mode in MODES:
            counter = Counter(6,mode)
            mask,held = counter.begin(1,0,{})
            self.assertEqual(len(mask),8)
            self.assertEqual(held,315 if mode in ("both","pre") else 336)
            with self.assertRaises(ValueError):
                counter.begin(2,0,{})
            debit = counter.finish(1,dict.fromkeys(range(8),0))
            self.assertEqual(debit,336 if mode == "previous" else 315)
            with self.assertRaises(ValueError):
                counter.begin(1,0,{})
            counter.begin(2,0,dict.fromkeys(range(8),0))
            with self.assertRaises(ValueError):
                counter.finish(2,{},False)
            with self.assertRaises(ValueError):
                counter.begin(3,0,{})
