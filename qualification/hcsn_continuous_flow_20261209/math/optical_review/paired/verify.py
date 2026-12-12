"""Paired R22 decision and synchronization checks using the preserved device logs."""
from cpu import *
from stats import *
if __name__=='__main__':os.sched_setaffinity(0,{2})

def signs(x):return dict(positive=int(sum(x>0)),zero=int(sum(x==0)),negative=int(sum(x<0)))
def overlap(y,p,q):
    v=p==y; w=q==y
    d=v.astype(int)-w.astype(int)
    changes=int(sum(p!=q))
    gains=int(sum(d>0)); losses=int(sum(d<0))
    both_wrong_different=int(sum(~v&~w&(p!=q)))
    assert changes==gains+losses+both_wrong_different
    deltas=np.array([sub.sum() for section in d.reshape(3,-1) for sub in np.array_split(section,5)])
    return dict(different=changes,both_right=int(sum(v&w)),gain=gains,loss=losses,
        both_wrong_different=both_wrong_different,both_wrong_same=int(sum(~v&~w&(p==q))),
        case_deltas=deltas.tolist(),by_case=signs(deltas),
        per_seed_net=d.reshape(3,-1).sum(axis=1).tolist(),
        per_fold_net=deltas.reshape(3,5).sum(axis=0).tolist(),
        per_image_net_m3_to_3=np.bincount(3+d.reshape(3,-1).sum(axis=0),minlength=7).tolist())

def transfer(raw,P):
    # A descriptive old-split comparison, using only the original decision files.
    jw=BASE/'joint'/'HELD.npz'; ds=BASE/'descent'/'R20_HELD.npz'
    assert checksum(jw)=='6d985188ab4c66e07fbd51f3b20dffd5d8e2d7f1dc6cdf3306000b83e270306a'
    assert checksum(ds)=='a71bc65b36b540199355e7ee5e48cd03e2d246199e3651d8f11a5508a4f30af5'
    J=np.load(jw,allow_pickle=False); D=np.load(ds,allow_pickle=False)
    y=raw['labels']; ids=raw['indices']
    assert np.array_equal(y,J['labels']) and np.array_equal(y,D['labels'])
    q=read(STUDY/'JOINT_GPU.json'); k=read(STUDY/'STATIONARY_GPU.json')
    assert q['passed'] and k['passed'] and q['input_sha']==k['input_sha']==INPUT
    old=np.array_split(np.arange(len(y)),5)
    w=J['predictions'][:,8,0]
    out=dict(summary={},intersections=[])
    for i,a in enumerate(old):
        for j,b in enumerate(SPLITS):
            n=len(np.intersect1d(a,b))
            if n:
                common=len(y)-len(a)-len(b)+n
                out['intersections'].append(dict(old=i,new=j,n=n,common_training=common,
                                      share_of_old_train=common/(len(y)-len(a)),jaccard=common/(len(y)-n)))
    assert sum(r['n'] for r in out['intersections'])==len(y)
    for i,step in enumerate(['5','20','50']):
        d=D['predictions'][:,i+2]
        offset=0
        for j,f in enumerate(old*3):
            sub=slice(offset,offset+len(f))
            for dev,name,p in [(q,'warm50',w),(k,'diagonal'+step,d)]:
                row=dev['folds'][j]
                assert row['start']==f[0] and row['seed']==[271,577,911][j//5]
                assert digest(p[sub])==row['models'][name][-1]
                assert int(sum(p[sub]==y[f]))==row['models'][name][0]
            offset+=len(f)
        wins=lambda a:(a.reshape(3,-1)==y).sum(0)
        newwins=lambda tag:wins(P[:,TAGS.index(tag)].reshape(3,-1)[:,np.argsort(ids)])
        u=wins(d)-wins(w)
        v=newwins('inverse'+step)-newwins('warm50')
        tab=np.bincount((u+3)*7+v+3,minlength=49).reshape(7,7)
        out['summary'][step]=dict(old_delta=int(u.sum()),new_delta=int(v.sum()),both_positive=int(tab[4:,4:].sum()),
            both_negative=int(tab[:3,:3].sum()),opposite_sign=int(tab[:3,4:].sum()+tab[4:,:3].sum()),
            both_tie=int(tab[3,3]),cross_net_old_rows_new_columns=tab.tolist())
    write(HERE/'TRANSFER.json',out,True)

def main():
    loc,data=archives(HERE)
    rows,y,P=start_checks(loc,data,179,0)
    src=STUDY/'PAIRED_GPU.json'
    ref=read(src)
    assert P.shape==(5391,12) and loc['order']==TAGS
    prov=evidence(ref,checksum(src),179,ARMS,22)
    prov['loss_errors']={t:0. for t in TAGS}
    prov.pop('max_device_loss_spread')
    out=dict(cpu_sha=checksum(HERE/'CPU.json'),held_sha=loc['held_sha'],loss_tolerance=TOL,provider=prov,
             finite_difference_error=max(a['err'] for a in rows[0]['finite']),endpoints={},pairs={})
    start=0
    for j,row in enumerate(rows):
        ep=ref['folds'][j]
        for k in ['seed','start','center_sha','n']:assert row[k]==ep[k]
        assert set(ep['models'])==set(TAGS)
        check_order(ep,ARMS,j,1)
        assert ep['single_ns']==ep['models']['direct'][1]>ep['setup_ns']>0
        for arm,steps in [('inverse',[5,20,50]),('reverse',[5,20,50]),('warm',[10,50]),('zero',[10,50]),('joint',[200])]:
            base=ep['setup_ns'] if arm=='joint' else ep['single_ns']
            assert np.all(np.diff([base]+[ep['models'][arm+str(step)][1] for step in steps])>0)
        for name in ('inverse','reverse'):
            seq=row['branches'][name]['back']
            choices(seq,ep,prov,name,50,j)
        assert row['branches']['inverse']['back']==row['branches']['reverse']['back']
        sl=slice(start,start+row['n'])
        for i,t in enumerate(TAGS):
            checkpoint(row,ep,prov,t,22,P[sl,i],y[sl],j)
            e=abs(ep['models'][t][2]-row['models'][t]['loss'])
            prov['loss_errors'][t]=max(prov['loss_errors'][t],e)
        start+=row['n']
    assert start==5391
    print(prov)
    offset=lambda key:np.array([r[key]*1.e-6 for r in ref['folds']])[:,None]
    base={t:offset('setup_ns' if t.startswith('joint') else 'single_ns') for t in TAGS}
    times={t:np.array([r['models'][t][1]*1.e-6 for r in ref['folds']])[:,None] for t in TAGS}
    position=lambda tag:np.array([r['order'].index(tag.rstrip('0123456789')) for r in ref['folds']])[:,None]
    for arm in ARMS:assert np.array_equal(np.sort(position(arm).reshape(3,5),axis=1),np.tile(np.arange(5),(3,1)))
    out['trajectory_max']={k:max(r['inverse_reverse'][k] for r in rows) for k in rows[0]['inverse_reverse']}
    for arm in ('inverse','reverse'):
        trace=[r['branches'][arm] for r in rows]
        out[arm]=dict(backtrack_counts=np.bincount(np.array([r['back'] for r in trace]).ravel()).tolist(),
                      **{k:min(r[k] for r in trace if r[k] is not None) for k in ('min_gain','min_accept_slack','min_reject_slack')},
                      **{k:max(r[k] for r in trace) for k in ('max_derivative_error','max_readout_gradient')})
    for arm in ('warm','zero','joint'):
        out[arm]={k:max(r['branches'][arm][k] for r in rows) for k in rows[0]['branches'][arm]}
    for i,t in enumerate(TAGS):
        p=P[:,i]
        out['endpoints'][t]=dict(correct=int(sum(p==y)),accuracy=float((p==y).mean()),total_ms=span(times[t]),
            per_seed_correct=(p==y).reshape(3,-1).sum(axis=1).tolist(),loss=np.mean([r['models'][t]['loss'] for r in rows]),
            min_margin=min(r['models'][t]['margin'] for r in rows))
    for a,b in [('inverse5','warm50'),('inverse20','warm50'),('inverse20','reverse20'),
           ('inverse5','reverse5'),('inverse50','reverse50'),('inverse50','warm50'),
           ('zero10','warm10'),('zero50','warm50'),('inverse5','joint200'),('inverse5','warm10')]:
        i,j=TAGS.index(a),TAGS.index(b)
        pair=overlap(y,P[:,i],P[:,j])
        first=position(a)<position(b)
        pair['total']=comparison(times[a],times[b],first)
        pair['updates_only']=comparison(times[a]-base[a],times[b]-base[b],first)
        for label,source in [('cpu',rows),('device',ref['folds'])]:
            k='loss' if label=='cpu' else 2
            diff=np.array([r['models'][a][k]-r['models'][b][k] for r in source])
            pair[label+'_loss_difference']=dict(max_abs=max(abs(diff)),mean=diff.mean(),counts=signs(diff))
        out['pairs'][a+'_vs_'+b]=pair
        print(a,b,pair['total']['cases']['median'],pair['total']['cases']['faster'],pair['gain'],pair['loss'])
    write(HERE/'RESULT.json',out,True)
    assert not prov['exceptions']
    transfer(data,P)
if __name__=='__main__':main()
