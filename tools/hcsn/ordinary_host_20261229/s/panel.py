"""Frozen prequential protocol. issue() cannot see this horizon's observation."""
from window import HERE,PLAN,sha,score,Q,canonical,counts,unpack,features
import json
FIXED=('parent',)+tuple('s'+str(i) for i in range(5))
CHEAP=('half','previous','fast','slow','dual')
ADAPTIVE=('direct','one_pause','cumulative')
ALL=FIXED+CHEAP+ADAPTIVE
SIZES=('0.1B','0.5B','1B')
def obj(p):return json.loads((HERE/p).read_bytes())

class Online:
    def __init__(self):
        self.fast=self.slow=self.previous=Q//2
        self.last=0
        self.pause=False
        self.total=[0]*6
        self.pending=None
    def issue(self,options):
        if self.pending is not None:raise ValueError('unconfirmed result')
        assert len(options)==6 and all(type(v)is int and 0<=v<=Q for v in options)
        winner=max(range(6),key=lambda i:self.total[i])
        if self.total[winner]-self.total[0]<=1<<29:winner=0
        routes=(self.last,0 if self.pause else self.last,winner)
        baseline=(Q//2,self.previous,self.fast,self.slow,(self.fast+self.slow+1)//2)
        out=[*options,*baseline,*(options[i] for i in routes)]
        self.pending=tuple(out)
        return out,list(routes)
    def observe(self,s):
        if self.pending is None:raise ValueError('unissued')
        points=[score(v,s) for v in self.pending]
        self.pending=None
        self.total=[a+b for a,b in zip(self.total,points[:6])]
        self.previous=s*(Q//4)
        self.fast=(self.fast+self.previous+1)//2
        self.slow=(7*self.slow+self.previous+4)//8
        self.pause=points[ALL.index('direct')]<points[0]
        self.last=s+1
        return points

def replay(rows,labels):
    model=Online()
    result=[]
    for i,row in enumerate(rows):
        guesses,routes=model.issue(row)
        s=labels[i]
        result.append([guesses,routes,s,model.observe(s)])
    return result

def aggregate(trials):
    n=len(trials)
    assert n in (128,256)
    col=lambda k:[row[3][ALL.index(k)] for row in trials]
    sums={k:sum(col(k)) for k in ALL}
    main=sums['cumulative']
    cheap=max(CHEAP,key=sums.get)
    def chunks(k):
        return [sum(col(k)[j:j+16]) for j in range(0,n,16)]
    diffs={k:[a-b for a,b in zip(chunks('cumulative'),chunks(k))] for k in ('parent','dual')}
    both=sum(min(p,d)>0 for p,d in zip(diffs['parent'],diffs['dual']))
    prev=0
    switches=0
    for _,paths,_,_ in trials:
        switches+=prev!=paths[-1]
        prev=paths[-1]
    return dict(frames=n,totals_q32=sums,
        mean={k:round(u/(n<<32),9) for k,u in sums.items()},
        cumulative_delta={k:round((main-sums[k])/(n<<32),9) for k in ALL if k!='cumulative'},
        best_cheap=cheap,both_blocks_won=both,block_deltas_q32=diffs,
        site_pass=(main>max(sums['parent'],sums[cheap]) and both>=6) if n==128 else None,
        cumulative_routes={k:sum(row[1][2]==i for row in trials) for i,k in enumerate(FIXED)},
        cumulative_switches_from_parent=switches if n==128 else None,
        selected_trace=sha(canonical(trials)))

def panel(size):
    snapshot=obj(size+'.json')
    assert snapshot['size']==size and snapshot['plan']==PLAN
    seq=unpack()
    assert snapshot['inputs']==sha(canonical([features(v) for v in seq]))
    assert len(snapshot['all_scores'])==256
    rows=[]
    for j,source in enumerate(seq):
        xs=snapshot['all_scores'][128*j:128*(j+1)]
        rows.append(replay(xs,counts(source)))
    sites=[aggregate(r) for r in rows]
    return dict(site=sites,combined=aggregate(rows[0]+rows[1]),passed=all(k['site_pass'] for k in sites))

if __name__=='__main__':print(json.dumps({s:panel(s) for s in SIZES},separators=(',',':'),sort_keys=True))
