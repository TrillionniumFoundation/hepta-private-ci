"""An exact index of prices from strictly earlier calendar days."""
from bisect import bisect_right
from collections import defaultdict
from fractions import Fraction
from itertools import chain
from ..direct_flight.simulator import check,PROFILES
from ..direct_flight_half.front import offers,view
from ..direct_flight_half.codec import valid,LAG
from ..direct_flight_synergy.links import Request,relevant,front,INF
from ..direct_flight_hint.history import Memory

MODES = ("full","dirty","sparse")
STATS = ("lookups","dirty_slots","available","emitted","peak_keys","peak_rows",
         "peak_history","peak_memo","history_tests","new_records")


def staircase(rows):
    best,limit = [],INF
    for t,v in sorted(rows):
        if v<limit:
            best.append((t,v))
            limit = v
    return best


class Calendar:
    def __init__(self):
        self.bound = {}
        self.tests = self.touched = self.days = 0

    def close(self,day,cell):
        check(day==self.days,"chronology")
        additions = defaultdict(list)
        for a,b,start,end,mask,lo,hi in cell.legs:
            for j,(cabin,n) in enumerate(PROFILES):
                if mask>>j&1:
                    v = n*(lo if cabin=="economy" else hi)
                    if v<65536:
                        additions[0,a,b,j].append((end,v))
                        additions[1,a,b,j].append((-start,v))
                        self.touched += 2
        for key,rows in additions.items():
            self.bound[key] = staircase(chain(self.bound.get(key,()),rows))
        self.days += 1

    def can(self,k,edge,piece,high):
        self.tests += 1
        side,u,t,p = piece
        a,b = edge
        if u in edge:
            return False
        if side:
            key,upper = (0,a,u,k%3),t-LAG
        else:
            key,upper = (1,u,b,k%3),-t-LAG
        records = self.bound.get(key,())
        at = bisect_right(records,(upper,INF))
        return bool(at and records[at-1][1]+p<high)


def ranked(row):
    return Fraction(row[-2],row[-1]),row


class Search:
    def __init__(self,mode,edges):
        check(mode in MODES,"mode")
        self.mode,self.edges = mode,edges
        self.prior = Calendar() if mode=="sparse" else Memory()
        self.cache = {}
        self.stats = dict.fromkeys(STATS,0)

    def refresh(self,k,d,cell):
        a,b = edge = self.edges[k//3]
        stamp = d,len(cell.start[a]),len(cell.end[b])
        if k in self.cache and self.cache[k][0]==stamp:
            return self.cache[k][1]
        self.stats["dirty_slots"] += 1
        if self.mode=="dirty":
            rows = [(k,*q,d) for q in view(k,self.edges,cell,d) if valid((k,*q,d))]
            screened = self.prior.screen(rows,self.edges)["past"]
        else:
            query = Request(0,k,a,b,d)
            candidates = relevant(query,chain(cell.start[a],cell.end[b]))
            accepted = front(x for x in candidates if self.prior.can(k,edge,x,d))
            screened = [(k,*q,d) for q in accepted if valid((k,*q,d))]
        ordered = sorted(map(ranked,screened))
        self.cache[k] = stamp,ordered
        return ordered

    def find(self,cell,known,public):
        st = self.stats
        st["lookups"] += len(cell.direct)
        if self.mode=="full":
            st["dirty_slots"] += len(cell.direct)
            eligible = self.prior.screen(offers(cell,self.edges)[0],self.edges)["past"]
            st["available"] += len(eligible)
            for row in eligible:
                k = row[0]
                if (row not in known and
                    row[-1]<=min(cell.price.get(k,INF),public.get(k,INF))):
                    st["emitted"] += 1
                    return (row,)
            return ()
        best,count = None,0
        for k,d in cell.direct.items():
            ordered = self.refresh(k,d,cell)
            count += len(ordered)
            if d<=min(cell.price.get(k,INF),public.get(k,INF)):
                for candidate in ordered:
                    if candidate[1] not in known:
                        best = candidate if best is None else min(best,candidate)
                        break
        st["available"] += count
        st["peak_rows"] = max(st["peak_rows"],count)
        st["peak_keys"] = max(st["peak_keys"],len(self.cache))
        if best is not None:
            st["emitted"] += 1
            return (best[1],)
        return ()

    def close(self,day,cell):
        st = self.stats
        self.cache.clear()
        if self.mode=="sparse":
            self.prior.close(day,cell)
            st["history_tests"] = self.prior.tests
            st["new_records"] = self.prior.touched
            count = sum(map(len,self.prior.bound.values()))
        else:
            st["history_tests"] += len(self.prior.cache)
            st["peak_memo"] = max(st["peak_memo"],len(self.prior.cache))
            st["new_records"] += len(cell.legs)
            count,_ = self.prior.close(day,cell)
        st["peak_history"] = max(st["peak_history"],count)
