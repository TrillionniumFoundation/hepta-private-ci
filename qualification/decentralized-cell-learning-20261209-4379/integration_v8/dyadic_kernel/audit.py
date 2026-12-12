"""Independent exact integer re-reduction, loss checks and state-by-state bit comparisons."""
from pathlib import Path
import json,lzma,hashlib,math,struct,itertools
import numpy as np
from verify import root,sha,verify
from cases import design
from cases import MODES as modes,WIDTHS as layouts,plan
dims=dict(drive_raw=1,writer_raw=2,drift=1,written=21,augmented=81,spatial=36,
          hit=4,density=21,increments=6,boundary=1,clock=1,features=7,physical_width=1)
state=['clock','boundary','density']
features=['event','content_0','content_1','risk','margin','occupation','call']
scopes={'full':264,'held':200}
def b(x):return x.view('<u8')
def same_rows(x,y):return (b(x)==b(y)).all(1)
def load():
    files,summary=verify()
    stream=files['TRACES.bin']
    meta=json.loads(files['INDEX.json'])
    table={}
    spans=[]
    for field,bank in meta['bank'].items():
        samples={}
        for digest,s in sorted(bank.items(),key=lambda a:a[1]['offset']):
            a=s['offset'];z=a+s['size']
            assert z<=len(stream) and 0<=a<z
            spans.append((a,z))
            x=np.frombuffer(stream[a:z],dtype='<u8').reshape(s['shape'])
            if s['xor_base'] is not None:x=np.bitwise_xor(x,b(samples[s['xor_base']]))
            assert sha(x.tobytes())==digest
            v=x.view('<f8')
            assert np.isfinite(v).all()
            samples[digest]=v
        table[field]=samples
    ranges=sorted(spans)
    assert ranges[0][0]==0 and ranges[-1][1]==len(stream) and all(i[1]==j[0] for i,j in zip(ranges,ranges[1:]))
    shape={k:(264,d) for k,d in dims.items()}
    for scope in scopes:
        for name,s in dict(gram=(8,8),cross=(8,1),parameters=(1,8),predictions=(264,1),batch_predictions=(264,1)).items():
            shape[scope+'_'+name]=s
    assert set(shape)==set(table)
    for k in shape:assert all(x.shape==shape[k] for x in table[k].values())
    assert meta['feature_names']==features
    assert meta['mode_order']==modes and meta['layouts']==layouts
    tracks={a['name']:a for a in meta['tracks']}
    assert set(tracks)=={f'{m}-{w}' for m,w in itertools.product(modes,layouts)}
    for field in table:
        assert set(table[field])=={t['references'][field] for t in tracks.values()}
    values={n:{k:table[k][v] for k,v in t['references'].items()} for n,t in tracks.items()}
    raw=np.array(design()['episodes'],dtype='<f8').reshape(264,4)
    dt=np.array(design()['ticks_us'],dtype='<f8')
    for name,t in values.items():
        assert np.array_equal(b(t['boundary'][:,0]),b(raw[:,2]))
        assert np.array_equal(t['clock'].reshape(33,8),np.cumsum(dt,axis=1))
        mode,w=name.split('-')
        plans=plan(design()['ticks_us'],mode,w)
        assert tracks[name]['partition_count']==sum(map(len,plans))
        padded=0
        for tick,segments in enumerate(plans):
            seen=[]
            for clock,micros,ids,physical in segments:
                seen.extend(ids)
                padded+=len(physical)-len(ids)
                for ep in ids:
                    row=ep*8+tick
                    assert int(t['physical_width'][row,0])==len(physical)
                    assert int(t['clock'][row,0])==clock+micros
            assert sorted(seen)==list(range(33))
        assert tracks[name]['scheduled_duplicates']==padded
    return summary,meta,tracks,values,raw
def exact_moments(x,y,n):
    # Span all binary64 values by a common power of two. No cloud code or Fraction imported.
    rows=[[float(v).as_integer_ratio() for v in [*x[i],1.0,y[i]]] for i in range(n)]
    den=max(d for row in rows for _,d in row)
    assert den&(den-1)==0
    cols=list(zip(*[[a*(den//d) for a,d in row] for row in rows],strict=True))
    entries=[]
    G=np.zeros((8,8));C=np.zeros((8,1))
    for i,j in [(i,j) for i in range(8) for j in range(i+1)]+[(i,8) for i in range(8)]:
        u=sum(a*c for a,c in zip(cols[i],cols[j],strict=True))
        v=den*den
        g=math.gcd(u,v)
        entries.append([str(u//g),(v//g).bit_length()-1])
        if j==8:C[i,0]=u/v
        else:G[i,j]=G[j,i]=u/v
    return sha(json.dumps(entries,separators=(',',':')).encode()),G,C
def verify_solves(tracks,arrays,y):
    cache={}
    residual=0
    pred_error=0
    for name,x in arrays.items():
        for s,n in scopes.items():
            k=(tracks[name]['references']['features'],n)
            if k not in cache:cache[k]=exact_moments(x['features'],y,n)
            digest,G,C=cache[k]
            info=tracks[name]['solvers'][s]
            assert digest==info['exact_sha256'] and info['solves']==1 and info['active_readout_unchanged']
            assert np.array_equal(b(G),b(x[s+'_gram'])) and np.array_equal(b(C),b(x[s+'_cross']))
            w=x[s+'_parameters'][0]
            residual=max(residual,max(abs(math.fsum(float(a)*float(v) for a,v in zip(row,w,strict=True))
                    +(.01*float(w[i]) if i<7 else 0.)-float(C[i,0])) for i,row in enumerate(G)))
            pred=np.array([math.fsum([float(c)*float(v) for c,v in zip(row,w[:7],strict=True)]+[float(w[7])])
                           for row in x['features']])
            for label in ['predictions','batch_predictions']:
                pred_error=max(pred_error,float(np.max(abs(x[s+'_'+label][:,0]-pred))))
            observed=x[s+'_predictions'][:,0]
            assert abs(float(np.mean((observed[:n]-y[:n])**2))-info['train_mse'])<1e-12
            if n<264:assert abs(float(np.mean((observed[n:]-y[n:])**2))-info['holdout_mse'])<1e-12
    return dict(independent_ridge_fits=64,unique_feature_size_combinations=len(cache),
                exact_moment_hashes_match=True,all_rounded_G_and_C_bitwise_match=True,
                largest_absolute_unscaled_normal_residual=residual,largest_prediction_vs_fsum=pred_error)
def measure(x,y):
    assert x.shape==y.shape and len(x.shape)==2
    err=abs(x-y)
    scale=1+np.maximum(abs(x),abs(y))
    changed=b(x)!=b(y)
    where=np.argwhere(changed)
    return dict(scalars=x.size,changes=int(changed.sum()),affected_rows=int(changed.any(1).sum()),
                first=None if not len(where) else [int(z) for z in where[0]],
                max_abs=float(np.max(err)),max_scaled=float(np.max(err/scale)),outside=int((err>1e-10*scale).sum()))
def isolate(x,y):
    same={k:same_rows(x[k],y[k]) for k in dims}
    prior=np.roll(same['density']&same['boundary']&same['clock'],1)
    prior[::8]=True
    inputs=dict(drive_raw=[],writer_raw=[],drift=['drive_raw'],written=['prior','writer_raw'],
                augmented=['drift'],spatial=['drift'],hit=['spatial'],density=['augmented','written'],
                increments=['augmented','written'])
    same['prior']=prior
    isolated={}
    for k,parents in inputs.items():
        ok=np.ones(264,bool)
        for j in parents:ok&=same[j]
        isolated[k]=[int(ok.sum()),int((ok&~same[k]).sum())]
    return isolated
def assess(tracks,arrays,reference,target):
    x,y=arrays[reference],arrays[target]
    stats={k:measure(x[k],y[k]) for k in x}
    for i,k in enumerate(features):stats['feature_'+k]=measure(x['features'][:,i:i+1],y['features'][:,i:i+1])
    for k in ('held_predictions','held_batch_predictions'):
        stats[k+'_test_only']=measure(x[k][200:],y[k][200:])
    for k in ('full_parameters','held_parameters'):
        stats[k+'_bias']=measure(x[k][:,7:],y[k][:,7:])
    for k in ('full','held'):
        stats[k+'_canonical_vs_partitioned']=measure(y[k+'_predictions'],y[k+'_batch_predictions'])
    gate=state+['features']+[s+'_'+k for s in scopes for k in ('gram','cross','parameters','predictions','batch_predictions')]
    exact_mom={s:tracks[reference]['solvers'][s]['exact_sha256']==tracks[target]['solvers'][s]['exact_sha256'] for s in scopes}
    return dict(reference=reference,target=target,stats=stats,isolated=isolate(x,y),
                exact_moments=exact_mom,all_exact=not any(stats[k]['changes'] for k in gate) and all(exact_mom.values()),
                state_exact=not any(stats[k]['changes'] for k in state),passed_scaled=not any(stats[k]['outside'] for k in gate),
                worst_scaled=max(stats[k]['max_scaled'] for k in gate))
def main():
    receipt,meta,tracks,arrays,raw=load()
    checked=verify_solves(tracks,arrays,raw[:,3])
    details={}
    report={}
    for key in tracks:
        m,w=key.split('-')
        refs={'native_one':'native-one','same_method_one':m+'-one',
              'matched_native':f'native-{w}','native_all':'native-all'}
        details[key]={t:assess(tracks,arrays,k,key) for t,k in refs.items()}
    for m in modes:
        rows=[k for k in tracks if k.startswith(m+'-')]
        report[m]={}
        for rel in ('native_one','same_method_one','matched_native','native_all'):
            V=[details[k][rel] for k in rows]
            report[m][rel]=dict(comparisons=len(V),all_exact=sum(q['all_exact'] for q in V),
                  exact_states=sum(q['state_exact'] for q in V),passed_scaled=sum(q['passed_scaled'] for q in V),
                  worst_scaled=max(q['worst_scaled'] for q in V),
                  by_field={k:dict(exact_count=sum(q['stats'][k]['changes']==0 for q in V),
                    most_changes=max(q['stats'][k]['changes'] for q in V),max_abs=max(q['stats'][k]['max_abs'] for q in V))
                    for k in V[0]['stats']})
        print(m,[(j,a['all_exact'],a['exact_states'],a['passed_scaled'],a['worst_scaled']) for j,a in report[m].items()])
    print('checks',checked)
    norm=max(float(np.linalg.norm(A,ord=np.inf)) for t in arrays.values() for A in t['spatial'].reshape(-1,6,6))
    print('maximum spatial norm',norm)
    labels=['drive_raw','writer_raw','drift','written','augmented','spatial','hit','density',
            'increments','features','full_parameters','held_parameters','held_predictions_test_only']
    denominators={}
    for m in modes:
        target=m+'-rotate'
        q=details[target]['native_one']
        print(target,{k:q['stats'][k]['changes'] for k in labels})
        denominators[m]={w:{k:tracks[m+'-'+w][k] for k in ('scheduled_duplicates','changed_copies','partition_count')} for w in layouts}
    print('compiler',meta['compiler'])
    overview=dict(receipt=receipt,maximum_spatial_norm=norm,checks=checked,summary=report,layout_counts=denominators,compiler=meta['compiler'],
                  source_sha256=sha(Path(__file__).read_bytes()),protocol_sha256=sha((root/'PROTOCOL.json').read_bytes()))
    for name,content in [('SUMMARY.json',overview),('DETAILS.json.xz',details)]:
        data=(json.dumps(content,sort_keys=True,separators=(',',':'))+'\n').encode()
        if name.endswith('.xz'):data=lzma.compress(data,preset=3)
        path=root/name
        if path.exists():
            old=path.read_bytes()
            if name.endswith('.xz'):
                assert json.loads(lzma.decompress(old))==content
            else:
                prior=json.loads(old)
                for k,a in prior['checks'].items():
                    if isinstance(a,float):
                        assert math.isclose(a,content['checks'][k],rel_tol=1e-9,abs_tol=1e-13)
                        content['checks'][k]=a
                assert content==prior
        else:
            with path.open('xb') as f:f.write(data)
if __name__=='__main__':main()
