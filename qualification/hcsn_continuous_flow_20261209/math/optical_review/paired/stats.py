"""Statistics for paired observations. Initialization is shared inside cases."""
from shared import *
def span(x):
    return dict(n=int(x.size),median=np.median(x),iqr=np.quantile(x,[.25,.75]).tolist(),
                minimum=x.min(),maximum=x.max())
def ratio(x):
    return dict(**span(x),faster=int(np.count_nonzero(x<1)),equal=int(np.count_nonzero(x==1)))
def comparison(A,B,before):
    a=np.median(A,axis=1)
    b=np.median(B,axis=1)
    raw=A/B
    pair=a/b
    return dict(case_ratios=pair.tolist(),cases=ratio(pair),
                per_seed_medians=np.median(pair.reshape(3,5),axis=1).tolist(),
                per_fold_medians=np.median(pair.reshape(3,5),axis=0).tolist(),
                all_repeats=ratio(raw),earlier=ratio(raw[before]),later=ratio(raw[~before]),
                median_repeat_ratios_per_case=ratio(np.median(raw,axis=1)),
                median_delta_ms=np.median(a-b),ratio_of_medians=np.median(a)/np.median(b),
                per_repeat_medians=np.median(raw,axis=0).tolist(),
                geometric_all=np.exp(np.mean(np.log(raw))),
                signs_by_seed=(pair<1).reshape(3,5).sum(axis=1).tolist(),
                all_three_faster_in_case=int(np.all(A<B,axis=1).sum()),
                none_faster_in_case=int(np.all(A>=B,axis=1).sum()))
def archives(folder):
    archive=folder/'HELD.npz'
    replay=folder/'REPLAY.npz'
    cpu=folder/'CPU.json'
    held_sha,cpu_sha=ORIGINAL[folder.name]
    assert checksum(archive)==checksum(replay)==held_sha
    assert checksum(cpu)==cpu_sha
    r=read(cpu)
    assert r['input_sha']==INPUT and r['held_sha']==held_sha and r['loss_tolerance']==TOL
    return r,np.load(archive,allow_pickle=False)
def check_order(row,arms,j,repeats):
    expected=[]
    for rotation in range(repeats):
        k=(j//5+j%5+rotation)%len(arms)
        expected+=arms[k:]+arms[:k]
    assert row['order']==expected
def start_checks(cpu,held,shift,index):
    rows=cpu['folds'][15*index:15*index+15]
    ids=held['indices']
    if ids.ndim==2:ids=ids[index]
    assert np.array_equal(ids,np.concatenate(split(shift))) and np.array_equal(np.sort(ids),np.arange(1797))
    y=np.tile(held['labels'][ids],3)
    pred=held['predictions'][5391*index:5391*(index+1)]
    assert len(rows)==15
    for j,r in enumerate(rows):
        ii=split(shift)[j%5]
        assert r['seed']==GROUPS[shift][j//5] and r['n']==len(ii) and r['start']==ii[0]
    return rows,y,pred
def evidence(ref,model,shift,arms,version):
    assert ref['schema']=='hepta.optical.r'+str(version) and ref['passed']
    assert ref['input_sha']==INPUT and ref['arms']==arms and len(ref['folds'])==15
    assert ref.get('shift',shift)==shift
    return dict(sha=model,device=ref['device'],hardware=ref['hardware'],torch=ref['torch'],
        matching_hashes=0,matching_choices=0,matching_correct=0,matching_predictions=0,max_loss_difference=0.,
        max_device_loss_spread=0.,exceptions=[])
def checkpoint(row,device,report,name,version,column,truth,j):
    item=row['models'][name]
    assert digest(column)==item['sha'] and int(sum(column==truth))==item['correct']
    if version==22:
        a,ns,f,b=device['models'][name]
        assert ns>0
    else:
        a,f,b,ns=device['models'][name]
        assert len(ns)==3 and min(ns)>device['setup_ns']
    e=abs(f-item['loss'])
    assert np.isfinite(f)
    report['max_loss_difference']=max(report['max_loss_difference'],e)
    report['matching_correct']+=int(a==item['correct'])
    if b==item['sha']:
        report['matching_hashes']+=1
        report['matching_predictions']+=len(column)
    if e>=TOL or b!=item['sha'] or a!=item['correct']:
        report['exceptions'].append([j,name,'endpoint',a-item['correct'],e,b==item['sha']])
def choices(local,device,report,arm,n,j):
    seq=device['choices'][arm]
    assert len(seq)==len(local)==n
    errors=np.flatnonzero(np.array(seq)!=local)
    report['matching_choices']+=n-len(errors)
    if len(errors):report['exceptions'].append([j,arm,'steps',errors.tolist()])
