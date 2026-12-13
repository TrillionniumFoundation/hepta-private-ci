from analyze import read,mid,median,csv_text,ms,Path,sys,math
def estimate(n,k,delta,burst,lo,hi,wire,tail,elapsed):
    # Constant-gap reference. All local features are from the completed prefix.
    fluid=(burst+(n-1)*max(burst,delta),burst+(math.ceil(.95*n)-1)*max(0,burst-delta))
    growth=(hi-lo)/(k-k//4)if hi-lo>max(2*delta,wire)else 0.
    local=(elapsed+(n-k)*(delta+growth),tail+(math.ceil(.95*n)-math.ceil(.95*k))*growth)
    return fluid,local
def results(path):
    q=read(path,'online');pilot=read(path,'pool');out=[]
    assert len(q)==64
    for task in ('wiki','ins'):
        for workers in (1,2,4,8):
            refs=[r for r in pilot if r['task']==task and r['workers']==workers and r['gap_ns']==0]
            assert len(refs)==5
            for delta in (75000,400000):
                rows=[r for r in q if r['task']==task and r['workers']==workers and r['gap_ns']==delta]
                assert sorted(r['rep']for r in rows)==list(range(4))
                predictions=[]
                for r in rows:
                    n=r['n'];k=r['observed']
                    assert k==math.ceil(n/4) and r['response_sha']==refs[0]['response_sha']
                    assert 0<r['prefix_span_ns']<r['actual_span_ns'] and r['actual_span_ns']>=(n-1)*delta
                    predictions.append(estimate(n,k,delta,mid(refs,'wall_ns')/n,r['lo_ns'],r['hi_ns'],r['path_ns'],r['prefix_p95_ns'],r['prefix_span_ns']))
                entry=dict(task=task,workers=workers,interval_us=delta//1000)
                for j,key in enumerate(('span','tail')):
                    actual=[r['actual_'+key+'_ns']for r in rows]
                    entry[key+'_ms']=ms(median(actual))
                    for b,method in enumerate(('fluid','local')):
                        pred=[v[b][j]for v in predictions]
                        ae=abs(median(pred)/median(actual)-1.)
                        entry[method+'_'+key+'_ms']=ms(median(pred))
                        entry[method+'_'+key+'_ape']=round(ae,5)
                        entry[method+'_'+key+'_ok']=int(ae<=.2)
                        entry[method+'_'+key+'_paired_ok']=sum(abs(x/y-1)<=.2 for x,y in zip(pred,actual))
                out.append(entry)
    return out
if __name__=='__main__':
    path=Path(sys.argv[1]);data=results(path);file=path/'online_scores.csv'
    if '--write'in sys.argv and not file.exists():file.write_text(csv_text(data))
    else:assert file.read_text()==csv_text(data)
    for k in data[0]:
        if k.endswith('_ok'):print(k,sum(r[k]for r in data))
