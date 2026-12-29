"""Compare full-window appearances to observed sampled starts without storing text."""
import base64,bisect,collections,hashlib,json,runpy,zlib
from pathlib import Path
P=Path(__file__).resolve().parent
def read(q):return json.loads((P/q).read_bytes())
def need(ok,why):
    if not ok:raise ValueError(why)
rng=runpy.run_path(str(P.parent/'work451/verify451.py'))
b=read('matches465.json')
a=read('../work461/matches461.json')
sizes=[r[-1]for r in read('../work461/ranges461.json')[:8]]
bases=[sum(n-64 for n in sizes[:k]) for k in range(9)]
need(len(b)==len(a)==3 and all(q['domain']==bases[-1] for q in b),'three fixed editions')
locations=[]
for p,q in zip(a,b):
    need(p['id']==q['id'] and {v['block']:v['matching_chapters'] for v in p['matched']}==
        {int(i):sorted({r[0]for r in rows})for i,rows in q['matches'].items()},'independent matching chapters')
    for i,rows in q['matches'].items():
        for ch,j,t in rows:
            need(1<=ch<=8 and 0<=j<sizes[ch-1]-64 and bases[ch-1]+j==t,'coordinate')
            locations.append((q['id'],int(i),ch,j,t))
results=[]
for seed,file in ((2931,'../work458/transfer458.b64'),(2932,'../work462/seed2932.b64'),(2933,'../work462/seed2933.b64')):
    x=json.loads(zlib.decompress(base64.b64decode((P/file).read_bytes(),validate=True)))
    tape=rng['schedule'](seed,400)
    need(len(x['runs'])==4 and len(tape)==3200 and all(r['starts']==rng['tape'](tape) and r['seed']==seed for r in x['runs']),'seed tape')
    groups=collections.defaultdict(list)
    for order,t in enumerate(tape):
        ch=bisect.bisect_right(bases,t)
        groups[ch].append((order,t-bases[ch-1]))
    pairs=[]
    for book,i,ch,j,t in locations:
        hits=[(index,64-abs(start-j))for index,start in groups[ch]if abs(start-j)<64]
        pairs.append(dict(book=book,block=i,chapter=ch,offset=j,start=t,draws=tape.count(t),
            overlapping_draws=len(hits),max_common_byte_run=max([0]+[size+1 for _,size in hits])))
    results.append(dict(seed=seed,arms_sharing_tape=4,exact_draws=sum(r['draws']for r in pairs),
        largest_aligned_overlap=max(r['max_common_byte_run']for r in pairs),rows=pairs))
print(json.dumps(dict(candidate_offsets=len(locations),matched_blocks=sum(len(r['matches'])for r in b),
    draws_per_seed=3200,per_seed=results,matching_starts=sum(r['exact_draws']for r in results)),
    sort_keys=True,indent=2))
