"""Verify all retained dynamic tracks, without replaying a provider job or loading PyTorch."""
from pathlib import Path
import sys,json,lzma,hashlib
from intervals import *
import law,frontend,ridge
if not __debug__:raise RuntimeError('assertions required')
ROOT=Path(__file__).resolve().parent
def save(filename,data):
    dest=ROOT/filename
    if dest.exists():
        old=dest.read_bytes()
        if dest.suffix=='.xz':old=lzma.decompress(old)
        if json.loads(old)!=data:raise ValueError('changed result '+filename)
    else:
        body=(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
        if dest.suffix=='.xz':body=lzma.compress(body,preset=3)
        with dest.open('xb') as f:f.write(body)
def inputs():
    sys.path.insert(0,str(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'dyadic_kernel'))
    import audit
    rec,meta,tracks,z,raw=audit.load()
    assert rec['trace_sha256']==meta['trace_sha256']=='2bf7c6551424ed6f748596d1731a4ded3cb66172056593909d640670a032a15e'
    assert meta['ridge']==.01 and meta['unpenalized_bias'] and meta['heldout_episodes']==list(range(25,33))
    assert meta['input_sha256']=='fece556e575db3b9e956ab259e08653a12306282e558432b95c0fa21b7b19562'
    audit.verify_solves(tracks,z,raw[:,3])
    groups={}
    for name,t in tracks.items():
        for k in ('boundary','clock','writer_raw','drive_raw','spatial','augmented','drift'):
            assert z[name][k].tobytes()==z['native-one'][k].tobytes()
        key=tuple((k,v) for k,v in sorted(t['references'].items()) if k!='physical_width')
        groups.setdefault(key,[]).append(name)
    assert len(groups)==8 and len(z)==32
    return meta,z,raw,list(groups.values())
def status(pair,digit=10):
    if Q(pair[1])<=Q(1,10**digit):return 'pass'
    if Q(pair[0])>Q(1,10**digit):return 'fail'
    return 'unresolved'
def accumulate(a,ops,references,cache,initial,Y,F,W,y,labels):
    local_d,local_f,rad_d,rad_f=law.pathwise(a,initial,ops,cache)
    D=arr(a['density'].reshape(264,3,7))
    V=arr(a['features'])
    state={'density':ridge.metric(D,Y),'features':ridge.metric(V,F)}
    for j,label in enumerate(labels):state[label]=ridge.metric(V[:,j],F[:,j])
    tick={}
    for label,local,rad,obs,truth in [('density',local_d,rad_d,D,Y),('features',local_f,rad_f,V,F)]:
        assert all(abs(p-q).lo<=r.hi for p,q,r in zip(obs.flat,truth.flat,rad.flat,strict=True))
        tick[label]=[dict(local=upper(mag(local[i::8])),propagated=upper(mag(rad[i::8])),
                          direct=upper(mag(obs[i::8]-truth[i::8]))) for i in range(8)]
    drift=[0,max(ridge.ratio_upper(rad_d,D),ridge.ratio_upper(rad_f,V))]
    combined=[drift]
    improved=[drift]
    fields={'density':state['density'],'features':state['features']}
    ridge_scopes={}
    for scope,ref in references.items():
        r,poly,projected=ridge.fit(a,y,scope,ref,rad_f)
        combined.append(poly);improved.append(projected)
        fields.update({scope+'_'+k:v for k,v in r['direct'].items()})
        ridge_scopes[scope]=r
    direct=ridge.combine(fields)
    worst=max(fields,key=lambda k:fields[k]['scaled_maximum'][1])
    prv=ridge.summarize_poly(ridge.poly_max(*combined))
    new=ridge.summarize_poly(ridge.poly_max(*improved))
    assert direct[0]<=min(prv['unit_bound'],new['unit_bound'])
    diags={'written':ridge.metric(arr(a['written'].reshape(264,3,7)),W),
           'first_hit_column':ridge.metric(arr(a['hit']),np.array([o.h for o in ops]))}
    return dict(direct=direct,worst_field=worst,worst_index=fields[worst]['index'],state=state,diagnostics=diags,
                ticks=tick,heads=ridge_scopes,propagated=prv,projected=new)
def scenario(meta,z,raw,groups,end_to_end):
    config=meta['configuration']
    gen=None
    inputs_raw={}
    a=z['native-one']
    if end_to_end:
        gen,base=frontend.front(raw,config,frontend.decode(meta),law.initialization(config))
        inputs_raw={k:ridge.metric(arr(a[k]),v) for k,v in base.items()}
    X,ops,Y,F,W=law.build(a,config,gen)
    for key,x in [('augmented','A'),('spatial','B')]:
        values=np.array([getattr(m,x) for m in ops]).reshape(a[key].shape)
        inputs_raw[key]=ridge.metric(arr(a[key]),values)
    y=arr(raw[:,3:4])
    refs={k:ridge.model(F,y,n) for k,n in [('full',264),('held',200)]}
    cache={}
    details={}
    lookup={}
    for names in groups:
        key=names[0]
        column=accumulate(z[key],ops,refs,cache,X,Y,F,W,y,meta['feature_names'])
        details[key]=column
        for name in names:lookup[name]=key
        print('raw' if gen else 'conditional',key,len(names),column['worst_field'],
              '%.5g %.5g %.5g'%(column['direct'][1],column['propagated']['unit_bound'],column['projected']['unit_bound']),flush=True)
    def aggregate(seq):
        keys=[details[v] for name,v in lookup.items() if name.split('-')[0] in seq]
        def count(digit):
            out={v:0 for v in ['pass','fail','unresolved']}
            for row in keys:out[status(row['direct'],digit)]+=1
            for tol in ('propagated','projected'):
                out[tol+'_sufficient']=sum(Q(e[tol]['unit_bound'])<=Q(1,10**digit) for e in keys)
            return out
        return dict(layouts=len(keys),direct=[max(e['direct'][i] for e in keys) for i in [0,1]],
            worst_propagated=max(e['propagated']['unit_bound'] for e in keys),
            worst_projected=max(e['projected']['unit_bound'] for e in keys),
            thresholds={'1e-'+str(d):count(d) for d in range(10,16)})
    modes=meta['mode_order']
    summaries={k:aggregate([k]) for k in modes}
    summaries['all']=aggregate(modes)
    info=dict(conditional=not end_to_end,common_frontend=inputs_raw,
          heads={k:r['info'] for k,r in refs.items()},group_for_layout=lookup,groups=len(groups),
          per_group={k:{i:v[i] for i in ['direct','worst_field','worst_index','propagated','projected']} for k,v in details.items()},
          summary=summaries)
    return info,details,dict(Y=Y,F=F,full_W=refs['full']['W'],held_W=refs['held']['W'],
                             full_P=refs['full']['P'],held_P=refs['held']['P'])
def main():
    data=inputs()
    a,d,u=scenario(*data,True)
    b,e,v=scenario(*data,False)
    comparison={k:ridge.metric(u[k],v[k]) for k in u}
    meta=data[0]
    report=dict(bits=BITS,trace_sha256=meta['trace_sha256'],parameters_sha256=meta['parameters_sha256'],
          full_inputs=a,conditional=b,reference_differences=comparison)
    save('SUMMARY.json',report)
    save('DETAILS.json.xz',dict(full_inputs=d,conditional=e))
    print(a['summary']['all'])
if __name__=='__main__':main()
