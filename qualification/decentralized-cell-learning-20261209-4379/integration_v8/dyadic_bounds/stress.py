"""Post hoc matched-feature perturbation study. Both sides use a real-valued solve."""
from rollout import inputs,save,status
from intervals import *
import ridge,frontend,law
def check():
    meta,z,raw,groups=inputs()
    c=meta['configuration']
    gen,_=frontend.front(raw,c,frontend.decode(meta),law.initialization(c))
    _,_,_,F,_=law.build(z['native-one'],c,gen)
    y=arr(raw[:,3:4])
    summaries={}
    all_heads={}
    grouped={}
    for k,a in z.items():grouped.setdefault(a['features'].tobytes(),[]).append(k)
    observed={names[0]:arr(z[names[0]]['features']) for names in grouped.values()}
    for n in (264,200):
        stats={}
        detailed={}
        for number in ('1e-1','1e-2','1e-3','1e-4','1e-5','1e-6','1e-7','1e-8','0'):
            reg=float(number)
            answer=ridge.model(F,y,n,reg,False)
            data={}
            for k,f in observed.items():
                obs=ridge.model(f,y,n,reg,False)
                feed={field:ridge.metric(obs[key],answer[key]) for field,key in [('parameters','W'),('predictions','P')]}
                if n<264:feed['held_test_only']=ridge.metric(obs['P'][n:],answer['P'][n:])
                data[k]=dict(direct=feed,kappa_infinity=obs['info']['kappa_infinity'],
                             gates={i:status(v['scaled_maximum']) for i,v in feed.items()})
            names=list(next(iter(data.values()))['gates'])
            results={}
            for label in ['all']+meta['mode_order']:
                relevant=[data[group[0]] for group in grouped.values() for k in group if label=='all' or k.startswith(label+'-')]
                assert len(relevant)==(32 if label=='all' else 8)
                results[label]={key:dict(pass_count=sum(r['gates'][key]=='pass' for r in relevant),
                           fail_count=sum(r['gates'][key]=='fail' for r in relevant),
                           unresolved=sum(r['gates'][key]=='unresolved' for r in relevant),
                           maximum=[max(r['direct'][key]['scaled_maximum'][idx] for r in relevant) for idx in (0,1)])
                           for key in names}
            detailed[number]=data
            stats[number]=dict(kappa_infinity=answer['info']['kappa_infinity'],lambda_binary64=reg.hex(),by_method=results)
            print(n,number,'kappa','%.5g'%answer['info']['kappa_infinity'][1],
                  {name:results['all'][name]['fail_count'] for name in names},flush=True)
        summaries[str(n)]=stats
        all_heads[str(n)]=detailed
    save('STRESS.json',dict(bits=BITS,trace_sha256=meta['trace_sha256'],for_each_digest=list(grouped.values()),fits=summaries))
    save('STRESS_DETAILS.json.xz',all_heads)
if __name__=='__main__':check()
