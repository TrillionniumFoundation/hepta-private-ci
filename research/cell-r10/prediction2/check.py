"""Independently recompute summaries, brute force route optimization and test prefix equivalence."""
import csv, random, itertools, json
from collections import Counter
import replay as q


def enumerate_radii():
    rng = random.Random(23887)
    count = 0
    for s in [1,2,3,11,61,127,997,999,1000,1001,1222,1703,3001]:
        for n in [0,1,8,9,10,11,19,20,21,39,80,96]:
            for _ in range(4):
                errors = sorted(rng.randrange(rng.choice((1,s,s//2+1,s+5,2*s))) for _ in range(n))
                for a,r in zip((1,2),q.search(errors,s)):
                    scored = [(1000*(n+1),-1,0,None)]
                    for x in range(s):
                        w = (1000*x)//s
                        score = (n+1)*w + 10000*a*(1+sum(e>x for e in errors))
                        scored.append((score,w,-x,x))
                    assert min(scored)[-1]==r,(s,errors,a,r,min(scored))
                    count += 1
    return count


def unchanged_prefix():
    rng = random.Random(4809)
    trials = 0
    for h,d in itertools.product([1,6,24],[0,6]):
        # Simulate unknown termination, gaps, huge jumps. The continuation cannot change
        # prior observations, issue order, fees or charges.
        data = {u:(u%3 if u<289 else 10**9*rng.randrange(-1,2))
                for u in range(400) if u<72 or rng.randrange(9)}
        state = q.Panel(h,d)
        for t in range(400+d):
            state.resolve(t-d,data.get(t-d))
            if t>=77:
                state.issue(t)
            u = t-d
            if u>=220 and u in data and u%25==0:
                prefix = q.clock({k:v for k,v in data.items() if k<=u},h,d)
                for row,v in zip(prefix,state.ledgers.values()):
                    assert row[4:13]==[v.n,v.err,0,v.review,v.forced,v.width,
                                       v.cost,state.ref,state.point]
                    trials += 1
        list(state.finish())
    return trials


def output():
    q.verify_files(q.ROOT, 'protocol.sha256')
    q.verify_files(q.SOURCE, 'inputs.sha256')
    with (q.SOURCE/'selective.csv').open() as f:
        base = [r for r in csv.reader(f)][1:]
    with (q.ROOT/'results.csv').open() as f:
        header,*raw = list(csv.reader(f))
    assert header == q.HEAD and len(raw)==420*16
    assert [r[:5]+r[6:] for r in raw if r[5]=='max96']==base
    groups = {}
    for r in raw:
        tag,i,h,d,k,name = r[:6]
        n,m,peak,review,_,w,c,b,a,ex,dead = map(int,r[6:])
        key = tag,i,h,d
        assert 0<=m<=n-review and m*10<=n and m*10-(n-review)<=ex<=10*int(k)
        assert c==1000*review+10000*m+w and c<=1050*n and peak==0 and 100*a<=102*b
        assert 0<=w<=999*(n-review)
        assert dead==int(n-review+10*int(k)-10*m<9)
        side = groups.setdefault((int(k),name),{})
        assert key not in side
        side[key] = (n,m,review,w,c,dead)
    assert len(groups)==16
    outputs = []
    for (k,name),g in groups.items():
        base = groups[k,'max96']
        assert len(base)==len(g)==420
        for group in ['all']+q.TAGS+['h1','h6','h24','d0','d6']:
            data = {key:r for key,r in g.items() if group in ('all',key[0],'h'+key[2],'d'+key[3])}
            n,m,r,w,c,dead = map(sum,zip(*data.values()))
            du = [row[4]-base[key][4] for key,row in data.items()]
            clusters = Counter()
            for key,delta in zip(data,du):
                clusters[key[:2]] += delta
            res = {'allow':k,'method':name,'group':group,'panels':len(data),'n':n,
                   'direct':n-r,'reviews':r,'misses':m,'width_milli':w,'cost_milli':c,
                   'delta_milli':sum(du),'cheaper':sum(v<0 for v in du),'dearer':sum(v>0 for v in du),
                   'worst_delta_milli':max(du),'series':len(clusters),
                   'series_cheaper':sum(v<0 for v in clusters.values()),
                   'series_dearer':sum(v>0 for v in clusters.values()),
                   'over_review':sum(x[4]>1000*x[0] for x in data.values()),
                   'stopped':dead,'silent':sum(x[0]==x[2] for x in data.values()),
                   'above_tenth':sum(10*x[1]>x[0]-x[2] for x in data.values())}
            outputs.append(res)
            if group=='all':
                print(k,name,n-r,m,c/1000,sum(du)/1000,res['cheaper'],res['dearer'],
                      res['over_review'],dead,res['silent'],res['above_tenth'])
    with (q.ROOT/'summary.csv').open('w') as f:
        w = csv.DictWriter(f,fieldnames=outputs[0],lineterminator='\n')
        w.writeheader()
        w.writerows(outputs)


if __name__ == '__main__':
    output()
    print('brute force',enumerate_radii(),'clock',unchanged_prefix())
