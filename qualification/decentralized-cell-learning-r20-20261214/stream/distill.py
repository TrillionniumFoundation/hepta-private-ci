"""Optional privileged training-task-only replay oracle. No use of evaluation labels as training."""
from simulator import *
from repair import reduce_train
from evaluate import verify,offline,summarize,manual

class Reduced:
    def __init__(self,s,shards):
        self.s=s
        self.shards=shards
        self.live={}
        self.charges={}
    def __getitem__(self,key):
        if key in self.live:return self.live[key]
        j,i=key
        assert 0<=i<74 and 0<=j<4
        own=self.shards[key]
        assert all(r['source']==j and r['i']==i for r in own)
        clean,info=reduce_train(self.s,own)
        self.charges[key]=info
        if clean:
            assert set(clean)=={i}
            y=clean[i]
            self.live[key]=[dict(i=i,source=j,trial=0,y=y,ok=1,turns=sum(y))]
        else:self.live[key]=[]
        return self.live[key]
    def costs(self):
        assert len(self.live)==296
        rows={}
        for j in range(4):
            parts=[v for (s,i),v in self.charges.items() if s==j]
            rows[str(j)]={k:sum(r[k] for r in parts) for k in parts[0]}
        return rows

def produce(repo):
    start=time.perf_counter()
    s,x,xt,groups,shards=dataset(repo)
    ready=time.perf_counter()
    source=Reduced(s,shards)
    assert not source.live
    with session() as h:
        # serve.batch() first opens source[s,i] after recording group prediction and testing membership.
        row=serve(h,x,xt,groups,source,'won')
    end=time.perf_counter()
    row['mode']='distilled'
    row['charges']=source.costs()
    row['artifact_sha']=fingerprint(['distilled.v1',row['full']['model'],row['teacher_input_sha']])
    row['meter']=dict(cli_segments=h.meter,input_wall_s=round(ready-start,5),session_wall_s=round(end-ready,5))
    return row

def score_archive(repo):
    s,x,xt,groups,shards=dataset(repo)
    raw=json.loads((HERE/'raw_distilled.json').read_text())
    source=Reduced(s,shards)
    verify(raw,x,xt,groups,source)
    assert source.costs()==raw['charges']
    assert raw['artifact_sha']==fingerprint(['distilled.v1',raw['full']['model'],raw['teacher_input_sha']])
    out=dict(panels={},details={})
    for key,zs in (('train',x),('test',xt)):
        stats=[]
        for i,z in enumerate(zs):
            plans=dict(raw['train'][str(i)] if key=='train' else raw['holdout'][i])
            if key=='test':
                for j,cut in enumerate(raw['audit']['sources']):
                    plans[f'without_{j}']=cut['cut']['pred'][i]
            r,_=offline(s,s.groups[key][i],z,plans)
            stats.append(r)
        out['panels'][key]=summarize(stats)
        out['details'][key]=stats
        if key=='test':
            out['panels']['novel_state']=summarize([r for r,z in zip(stats,xt) if z not in x])
            out['panels']['same_state']=summarize([r for r,z in zip(stats,xt) if z in x])
    return out

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('op',choices=['serve','score'])
    p.add_argument('--repo',type=Path,required=True)
    p.add_argument('--verify',action='store_true')
    args=p.parse_args()
    result=produce(args.repo) if args.op=='serve' else score_archive(args.repo)
    if args.verify:
        archive=json.loads((HERE/('raw_distilled.json' if args.op=='serve' else 'distilled.json')).read_text())
        for z in [result,archive]:z.pop('meter',None)
        assert json.loads(json.dumps(result))==archive
        print('verified',args.op)
    else:print(json.dumps(result,sort_keys=True,separators=(',',':')))
