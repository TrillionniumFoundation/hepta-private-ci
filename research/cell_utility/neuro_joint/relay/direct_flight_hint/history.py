from collections import defaultdict
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_synergy.links import INF
from ..direct_flight_half.codec import LAG


def index(items):
    result = defaultdict(set)
    for r in items:
        result[r[:2]].add(r)
    return result


def price(row,edges,catalogue,shift=False):
    k,side,u,t,p,d = row
    if shift:
        u = (u+1)%20
    start,end = edges[k//3]
    if u in (start,end):
        return INF
    key = (start,u) if side else (u,end)
    cabin,n = PROFILES[k%3]
    best = INF
    for _,_,departure,arrival,mask,lo,hi in catalogue.get(key,()):
        if not (mask >> (k%3) & 1):
            continue
        if ((side and arrival+LAG > t) or (not side and departure < t+LAG)):
            continue
        total = p+n*(lo if cabin=="economy" else hi)
        if total < d:
            best = min(best,total)
    return best


class Memory:
    def __init__(self):
        self.all = defaultdict(set)
        self.last = {}
        self.cache = {}
        self.dates = 0

    def screen(self,rows,edges):
        out = {"past":[],"last":[],"wrong":[]}
        for r in rows:
            if r not in self.cache:
                self.cache[r] = (price(r,edges,self.all)<INF,price(r,edges,self.last)<INF,
                                 price(r,edges,self.all,True)<INF)
            prior,latest,wrong = self.cache[r]
            check(not latest or prior,"prior covers previous day")
            if prior:
                out["past"].append(r)
            if latest:
                out["last"].append(r)
            if wrong:
                out["wrong"].append(r)
        return out

    def close(self,day,cell):
        check(day==self.dates,"one closure")
        self.last = index(cell.legs)
        for key,items in self.last.items():
            self.all[key].update(items)
        self.cache.clear()
        self.dates += 1
        return [sum(map(len,self.all.values())),len(cell.legs)]
