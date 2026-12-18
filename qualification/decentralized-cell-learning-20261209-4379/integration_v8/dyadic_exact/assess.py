"""Compare exact and rounded solves on retained layouts. No new cloud requests."""
from source import *
import integer as it
import numpy as np
from fractions import Fraction as Q
from collections import Counter
import platform
def record(w):return np.asarray(w,dtype='<f8').tobytes().hex()
def restore(h):
    x=np.frombuffer(bytes.fromhex(h),dtype='<f8')
    assert x.shape==(8,) and np.isfinite(x).all()
    return x
def generate():
    m,t,z,data,groups,budget=load()
    import law,ridge,frontend,rollout
    old=Path(rollout.__file__).resolve().parent
    archive=read(old/'DETAILS.json.xz')['full_inputs']
    cfg=m['configuration']
    gen,_=frontend.front(data,cfg,frontend.decode(m),law.initialization(cfg))
    _,_,_,F,_=law.build(z['native-one'],cfg,gen)
    y=law.arr(data[:,3:4])
    N=[('full',264),('held',200)]
    refs={(n,r):ridge.model(F,y,n,float(r),False) for _,n in N for r in REGS}
    local=ROOT/'FLOAT_HEADS.json.xz'
    compare=local.exists()
    existing=read(local)['heads'] if compare else {}
    current={}
    records={}
    local_equal=0
    for group in groups:
        key=group[0];a=z[key]
        features=a['features']
        print(key,len(group),flush=True)
        for scope,n in N:
            K,D,rows=it.moments(features,data[:,3],n)
            identity=it.wire(K,D)
            assert identity==t[key]['solvers'][scope]['exact_sha256']
            geom=it.geometry(K,D,rows,n)
            fields=archive[key]
            head=fields['heads'][scope]
            shared=[fields['state']['density'],fields['state']['features'],head['direct']['gram'],head['direct']['cross']]
            fixed=[max(v['scaled_maximum'][i] for v in shared) for i in range(2)]
            for reg in REGS:
                r=float(reg)
                index=key+'/'+str(n)+'/'+reg
                H,b=it.rounded(K,D,r)
                M=it.system(K,D,r)
                truth=refs[n,reg]
                bare=it.bareiss(M)
                it.check_solution(M,bare)
                wf=it.solve64(H,b)
                wr=it.refine(H,wf,it.residual(M,D,wf))
                current[index]=[record(wf),record(wr)]
                if compare:
                    local_equal+=int(current[index]==existing[index])
                    wf,wr=map(restore,existing[index])
                upstream=budget(key,n,reg,scope)
                results={}
                for name,w in [('float',wf),('refine',wr),('integer',bare[0]),('dot',bare[0])]:
                    if name=='dot':
                        pred=it.dot_once(rows,D,w)
                        it.verify_dot(rows,D,w,pred)
                    else:
                        pred=it.predict(features,w)
                        it.check_predict(rows,D,w,pred,geom)
                    measured=it.watch_once(rows,D,w,bare,pred)
                    if name=='dot':bound=measured
                    elif name=='integer':bound=it.bound_exact(bare,D,geom)
                    else:bound=it.bound64(it.residual(M,D,w),D,geom,r)
                    if bound is not None:assert measured<=bound
                    def pair(p,q):return ridge.metric(law.arr(p[:,None]),q)['scaled_maximum']
                    weight=pair(w,truth['W'])
                    forecasts=pair(pred,truth['P'])
                    test=pair(pred[n:],truth['P'][n:]) if n<264 else None
                    total=[max(fixed[i],weight[i],forecasts[i]) for i in range(2)]
                    rec=dict(direct=total,parameter_error=weight,prediction_error=forecasts,test_only=test,
                            measured_solver_error_upper=measured,solver_bound=bound,
                            prediction_sha256=hashlib.sha256(pred.astype('<f8').tobytes()).hexdigest(),
                            correctly_rounded_coefficients=sum(int(a==b) for a,b in zip(w.view('<u8'),bare[0].view('<u8'),strict=True)))
                    results[name]=rec
                routes={}
                for digit in DIGITS:
                    if not it.sufficient(upstream,0,digit):route='upstream'
                    else:
                        route='uncertified'
                        options=[(k,results[k]['solver_bound']) for k in ['float','refine','integer']]
                        options+=[('checked',results['integer']['measured_solver_error_upper']),('dot',results['dot']['solver_bound'])]
                        for k,bnd in options:
                            if it.sufficient(upstream,bnd,digit):route=k;break
                    if route not in ('uncertified','upstream'):
                        sel='integer' if route=='checked' else route
                        assert rollout.status(results[sel]['direct'],digit)=='pass'
                    routes[str(digit)]=route
                    if current[index]==(existing.get(index) or current[index]):
                        also,pred=it.ultimate(K,D,geom,rows,features,r,upstream,digit)
                        assert route==also
                        if pred is not None:
                            assert hashlib.sha256(pred.astype('<f8').tobytes()).hexdigest()==results[sel]['prediction_sha256']
                records[index]=dict(name=key,scope=scope,training_rows=n,lambda_text=reg,
                     exact_sha256=identity,layout_count=len(group),upstream=upstream,shared=fixed,
                     native_torch_direct=head['maximum'] if r==.01 else None,
                     gram_scale_bits=(D*D).bit_length()-1,determinant_bits=bare[2].bit_length(),
                     correctly_rounded_head=record(bare[0]),routes=routes,methods=results)
    if compare:
        print('identical local rounded and refined pairs',local_equal,'of',len(existing))
        if os.environ.get('REQUIRE_SAME_BLAS')=='1':assert existing==current
    else:
        store(local.name,dict(heads=current,python=platform.python_version(),numpy=np.__version__))
    store('RESULTS.json.xz',dict(trace_sha256=m['trace_sha256'],groups=groups,records=records))
    report(records,groups)
def report(records,groups):
    import rollout
    def row(items,k):
        labels=['float','refine','integer','dot']
        counts=Counter()
        for d in items:
            count=d['layout_count']
            route=d['routes'][str(k)]
            passed={}
            for name in labels:
                result=rollout.status(d['methods'][name]['direct'],k)
                assert result!='unresolved'
                passed[name]=result=='pass'
                if passed[name]:counts[name+'_pass']+=count
            if d['native_torch_direct'] is not None:
                ok=rollout.status([max(a,b) for a,b in zip(d['native_torch_direct'],d['shared'],strict=True)],k)
                if ok=='pass':counts['original_torch_pass']+=count
            counts['rows']+=count
            counts['selected_'+route]+=count
            if route not in ['uncertified','upstream']:counts['certified']+=count
            if passed['integer'] and not passed['float']:counts['integer_rescues']+=count
            if passed['float'] and not passed['integer']:counts['float_only_pass']+=count
            if passed['integer'] and not passed['refine']:counts['integer_over_refine']+=count
            if route in ['integer','checked','dot'] and passed['float']:counts['switched_despite_float_pass']+=count
            if route in ['uncertified','upstream'] and passed['integer']:counts['missed_integer_pass']+=count
        return dict(counts)
    entries=list(records.values())
    summary={}
    for k in DIGITS:
        all_rows=row(entries,k)
        by_lambda={reg:row([v for v in entries if v['lambda_text']==reg],k) for reg in REGS}
        summary[str(k)]=dict(all=all_rows,by_lambda=by_lambda)
        print('1e-'+str(k),all_rows)
    store('SUMMARY.json',dict(layouts=sum(map(len,groups)),unique_groups=len(groups),solves=len(entries),
           exactly_checked_coefficients=8*len(entries),checked_once_rounded_dots=264*len(entries),
           decision_matrix=summary))
if __name__=='__main__':generate()
