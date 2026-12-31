"""Offline scorer. Only bytes feed the executable. Labels, boundary positions and oracles remain here."""
from pathlib import Path
import os,json,sys,math,tempfile,subprocess
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import inputs as src
reg=src.reg
ARMS=src.names
K=10
alpha=reg['constants']['switch']
STAY=1-alpha+alpha/K
PENALTY=math.log(STAY*K/alpha)
GRID=['n','nll','brier','accuracy']
def write(folder,name,data):
    raw=(json.dumps(data,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
    with (folder/name).open('xb') as f:f.write(raw)
    print(name,len(raw),src.sha(raw),file=sys.stderr,flush=True)
    return src.sha(raw)


def invoke(stage,sequence,mode):
    p=subprocess.run([stage/'predictor',mode],cwd=stage,input=sequence,stdout=subprocess.PIPE,
                     timeout=450,check=True)
    assert len(p.stdout)==368*len(sequence)
    return np.frombuffer(p.stdout,'u1').reshape(-1,368)


def offline(cost):
    best=cost[0].copy()
    choose=np.empty((len(cost),K),'u1')
    for t in range(1,len(cost)):
        j=int(best.argmin())
        cutoff=best[j]+PENALTY
        change=best>cutoff
        choose[t]=change
        choose[t]*=j+1
        best=np.minimum(best,cutoff)+cost[t]
    path=np.empty(len(cost),'u1')
    path[-1]=best.argmin()
    for t in range(len(cost)-1,0,-1):
        j=int(path[t])
        q=choose[t,j]
        path[t-1]=int(q)-1 if q else j
    charged=float(cost[np.arange(len(cost)),path].sum()+PENALTY*np.count_nonzero(np.diff(path)))
    assert abs(best.min()-charged)<1e-4
    return path


def metrics(c):
    n=len(c)
    l=c[:,0].sum()
    b=c[:,1].sum()
    hits=int(c[:,2].sum())
    return dict(n=n,sum_nll=float(l),sum_brier=float(b),hits=hits,
                nll=float(l/n),brier=float(b/n),accuracy=hits/n)


def path_report(paths,reference,stats):
    n=len(reference)
    result={}
    constant=math.log(K)-(n-1)*math.log(STAY)
    for key,z in paths.items():
        st=stats[key]
        moves=int(np.count_nonzero(np.diff(z)))
        charged=st['sum_nll']+PENALTY*moves
        gap=charged+constant-stats['share10']['sum_nll']
        assert gap>=-1e-5
        result[key]=dict(changes=moves,cost=charged,bound=charged+constant,slack=gap,
                       agreement=float((z==reference).mean()))
    assert result['oracle_path']['cost']<=min(r['cost'] for r in result.values())+1e-6
    return result


def decode(raw):
    loss=raw[:,:288].copy().view('<f8').reshape(-1,18,2)
    bits=raw[:,288:292].copy().view('<u4')
    hits=((bits>>np.arange(18))&1).astype('f8')
    assert np.isfinite(loss).all() and (loss>=-1.e-12).all()
    return np.concatenate((loss,hits[:,:,None]),axis=2)


def compact(scores,ix):
    values=scores[ix]
    if not len(values):return {}
    m=values.mean(axis=0)
    return {name:[len(values),*(round(float(x),10) for x in row)] for name,row in zip(ARMS,m,strict=True)}


def make_strata(idxs,stream,bins,scores,deltas):
    pieces=[]
    edges=[]
    first=np.zeros(len(idxs),bool)
    for i,entry in enumerate(stream):
        t=entry['t']
        end=t+entry['hi']-entry['lo']
        section=dict(start=t,source=entry['id'],n=end-t,metrics=compact(scores,slice(t,end)),
                     cumulative_nll_difference=float(deltas[end-1]))
        pieces.append(section)
        if not i:continue
        first[t:t+8]=True
        edges.append((t,end))
    ages=reg['constants']['first_after_switch']
    bands={}
    for j,start in enumerate(ages):
        stop=ages[j+1] if j+1<len(ages) else len(idxs)
        chosen=np.concatenate([np.arange(t+start,min(u,t+stop)) for t,u in edges])
        bands[str(start)]=compact(scores,chosen)
    return dict(fields=GRID,by_piece=pieces,after_switch=bands,
               omitted_first_eight=compact(scores,~first),
               by_book={str(s):compact(scores,idxs==j+1) for j,s in enumerate(src.order)},
               literal64={name:compact(scores,bins==j) for j,name in enumerate(('short','old','earlier','novel'))})


def withdrawal(raw,scores):
    idx=np.flatnonzero(raw[:,336])
    points=reg['constants']['withdraw']
    steps=reg['constants']['withdraw_steps']
    assert np.array_equal(idx,np.concatenate([np.arange(s,s+steps) for s in points]))
    extra=raw[:,344:].copy().view('<f8')
    trials=[]
    for t in points:
        sl=slice(t,t+steps)
        bad=extra[sl,:2]
        right=scores[sl,17]
        trials.append(dict(at=t,count=steps,changed_laws=int(raw[sl,339].sum()),changed_leaders=int(raw[sl,338].sum()),
            sum_abs=float(extra[sl,2].sum()),wrong_minus_clean_nll=float((bad[:,0]-right[:,0]).sum()),
            wrong_minus_clean_brier=float((bad[:,1]-right[:,1]).sum()),
            wrong_minus_clean_hits=int(raw[sl,337].sum())-int(right[:,2].sum())))
    return trials


def score(stage,work,seq,stream,status):
    # The control sees exactly the same sequence. A separate shortened call changes all remaining inputs.
    records=invoke(stage,seq,'live')
    check=invoke(stage,seq,'control')
    assert np.array_equal(check[:,:336],records[:,:336])
    del check
    prefix=16384
    tail=invoke(stage,seq[:prefix]+bytes([0xa4])*127,'control')
    assert np.array_equal(tail[:prefix,:336],records[:prefix,:336])
    costs=decode(records)
    verification=src.snapshots(work,stage,seq,costs)
    n=len(seq)
    domain=np.empty(n,dtype='u1')
    oracle=np.empty_like(domain)
    for item in stream:
        start=item['t']
        s=slice(start,start+item['hi']-item['lo'])
        domain[s]=src.order.index(item['id'])+1
        oracle[s]=costs[s,:K,0].sum(axis=0).argmin()
    paths=dict(recent128=records[:,292],map10=records[:,293],oracle_source=domain,
               oracle_segment=oracle,oracle_path=offline(costs[:,:K,0]))
    t=np.arange(n)
    for idx,name in enumerate(('recent128','map10')):
        assert np.array_equal(costs[t,paths[name]],costs[:,14+2*idx])
    scores=np.concatenate([costs]+[costs[t,paths[name]][:,None,:] for name in ARMS[-3:]],axis=1)
    stats={m:metrics(scores[:,j]) for j,m in enumerate(ARMS)}
    delta=np.cumsum(scores[:,17,0]-scores[:,7,0])
    detail=make_strata(domain,stream,status,scores,delta)
    weights=records[:,296:336].copy().view('<f4')
    assert np.max(np.abs(weights.sum(axis=1)-1))<1e-6
    adverse=[j for j,row in enumerate(detail['by_piece']) if
             row['metrics']['share10'][1]>=row['metrics']['pool'][1]]
    summary=dict(stream_sha=src.sha(seq),scores=stats,penalty=PENALTY,base_cost=math.log(K)-(n-1)*math.log(STAY),
                 paths=path_report(paths,domain,stats),primary_minus_pool=float(delta[-1]),
                 no_gain_pieces=adverse,weights=weights.astype('f8').mean(axis=0).tolist(),
                 forecast_record=src.sha(records[:,:336].tobytes()),
                 prefix_test=prefix,control_exact=True,withdrawals=withdrawal(records,scores),
                 verification=verification)
    return summary,detail


def run(work,out):
    global np
    scratch=work/'context_owner'
    scratch.mkdir(exist_ok=True)
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=scratch) as dirname:
        stage=Path(dirname)
        ref=src.setup(work,stage)
        np=src.np
        subprocess.run(['rustc','--edition','2024','-C','opt-level=3','-C','overflow-checks=on',
                        str(D/'main.rs'),'-o',str(stage/'predictor')],cwd=stage,check=True)
        old=src.build(work,stage,ref)
        books,known=src.bodies(work)
        reports={}
        for label,plan in zip(('A','B'),reg['streams'],strict=True):
            seq,fresh=src.assemble(plan,books,known)
            item,detail=score(stage,work,seq,plan,fresh)
            item['strata']=write(out,'STRATA_'+label+'.json',detail)
            reports[label]=item
            print('done',label,file=sys.stderr,flush=True)
        stable={baseline:all(r['scores']['share10']['sum_nll']<r['scores'][baseline]['sum_nll']
                   for r in reports.values()) for baseline in ('pool','near','growing')}
        write(out,'RESULTS.json',dict(streams=reports,better_on_both=stable,projection=old))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('python3 -IB run.py WORK_ROOT NEW_OUTPUT')
    run(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
