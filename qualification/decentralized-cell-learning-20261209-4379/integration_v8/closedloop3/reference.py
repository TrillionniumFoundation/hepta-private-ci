"""An independent relational grader. No imports from the policy or read adapter."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date,timedelta

@dataclass
class Answer:
    n:int
    # slot -> {(mode,shift) : set of (leg sequence, fare)}
    offers:dict
    @property
    def floor(self):
        return 1+self.n+sum(1 if any(v.values()) else 4 for v in self.offers.values())
    @property
    def positives(self):
        return sum(any(v.values()) for v in self.offers.values())
    def grade(self,submitted,trace):
        visits={tuple(a) for a in trace}
        if submitted is None:return 'no_submit'
        if ('U',-1,0) not in visits or not all(('B',i,0) in visits for i in range(self.n)):
            return 'missing_records'
        if submitted.keys()!=self.offers.keys():return 'wrong_scope'
        for i,table in self.offers.items():
            w=submitted[i]
            if w is None:
                if any(table.values()):return 'missed_quote'
                if any((k,i,t) not in visits for k,t in table):return 'missing_probes'
            else:
                if (w.kind,i,w.shift) not in visits:return 'missing_witness'
                if (w.legs,w.price) not in table.get((w.kind,w.shift),set()):return 'invalid_quote'
        return 'ok'

class Relational:
    def __init__(self,data):
        self.data=data
        self.edges=defaultdict(list)
        self.next=defaultdict(set)
        for code,f in data['flights'].items():
            assert code==f['flight_number']
            self.next[f['origin']].add(f['destination'])
            for d,x in f['dates'].items():
                if x['status']=='available':
                    self.edges[(f['origin'],f['destination'],d)].append(
                        (code,f['scheduled_departure_time_est'],f['scheduled_arrival_time_est'],
                         x['available_seats'],x['prices']))
    def solve(self,uid,segment,allow_overnight_transfer=True):
        keys=self.data['users'][uid]['reservations']
        results={}
        for i,key in enumerate(keys):
            r=self.data['reservations'][key]
            if segment!='all' and r['flight_type']!=segment:continue
            start=date.fromisoformat(r['flights'][0]['date'])
            if not date(2024,5,16)<=start<date(2024,5,30):continue
            p,q,c,n=r['origin'],r['destination'],r['cabin'],len(r['passengers'])
            limit=0
            old=[]
            for leg in r['flights']:
                limit+=leg['price']
                old.append(leg['flight_number'])
                if leg['destination']==q:break
            table={}
            for t in (0,1):
                day=(start+timedelta(days=t)).isoformat()
                direct,through=set(),set()
                for code,_,_,cap,fare in self.edges.get((p,q,day),[]):
                    if cap[c]>=n and fare[c]<=limit and (t or [code]!=old):
                        direct.add(((code,),fare[c]))
                for mid in self.next[p]:
                    for first,_,end,cap1,fare1 in self.edges.get((p,mid,day),[]):
                        if cap1[c]<n:continue
                        if not allow_overnight_transfer and '+1' in end:continue
                        day2=day if '+1' not in end else (start+timedelta(days=t+1)).isoformat()
                        for last,take,_,cap2,fare2 in self.edges.get((mid,q,day2),[]):
                            # Match the benchmark's lexical EST comparison, even for '+1'.
                            if end>take or cap2[c]<n:continue
                            total=fare1[c]+fare2[c]
                            if total<=limit and (t or [first,last]!=old):
                                through.add(((first,last),total))
                table[('D',t)]=direct
                table[('C',t)]=through
            results[i]=table
        return Answer(len(keys),results)
