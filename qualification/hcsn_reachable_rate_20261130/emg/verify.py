"""Independent array, identity, metrics, cross-fit/split replay and exact p checks."""
import hashlib,itertools,json,sys
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from prepare_emg import SPLITS,digest,dump

def main(root,replay):
    archive=Path(root);replay=Path(replay)
    source=json.loads((archive/'fits/scores.json').read_text()); rerun=json.loads((replay/'fits/scores.json').read_text())
    held=np.load(archive/'fits/held.npz'); again=np.load(replay/'fits/held.npz')
    assert set(held.files)==set(again.files)
    for n in held.files:np.testing.assert_array_equal(held[n],again[n])
    y,u=held['y'],held['u']
    assert list(np.unique(u))==SPLITS['test'] and len(y)==288 and np.all(np.bincount(y)==48)
    assert source['means']==rerun['means'] and source['primary']==rerun['primary']
    same_ckpt=0;hashes=0
    for seed in (71,137,263):
        sources=[]
        for path in (archive,replay):
            b=path/'fits'/str(seed);seal=json.loads((b/'seal.json').read_text());sources.append(seal)
            assert digest(b/'seal.json')==json.loads((path/'fits/all_sealed.json').read_text())[str(seed)]
            for n,v in seal['files'].items():assert digest(b/n)==v;hashes+=1
        assert sources[0]['files']==sources[1]['files']
        same_ckpt+=len(sources[0]['files'])
    modalities={}
    for split in ('fit','dev','test'):
        m=json.loads((archive/'data'/(split+'.json')).read_text())
        m2=json.loads((replay/'data'/(split+'.json')).read_text())
        assert m['segments']==m2['segments'] and m['members']==m2['members']
        assert m['feature_file_sha256']==m2['feature_file_sha256']
        for person,v in m['per_participant_class_counts'].items():assert v==[4]*6
        modalities[split]=set(k['feature_sha256'] for k in m['segments'])
    assert all(a.isdisjoint(b) for a,b in itertools.combinations(modalities.values(),2))
    subj=sorted(set(u));group_res={}
    for name,meta in source['means'].items():
        by=[]
        for seed in (71,137,263):
            v=held[f'{seed}_{name}'];p=v if name=='svm' else v.argmax(1)
            hit=(p==y);per_subject=[hit[u==i].mean() for i in subj]
            assert np.isfinite(v).all()
            raw=source['per_seed'][str(seed)][name]
            assert int(hit.sum())==raw['pooled']['hit']
            np.testing.assert_allclose([hit[y==i].mean() for i in range(6)],[raw['by_class'][str(k+1)]['accuracy'] for k in range(6)])
            for i,j in zip(subj,per_subject):assert raw['by_subject'][str(i)]['accuracy']==j
            if name!='svm':
                logp=v-logsumexp(v,axis=1)[:,None];np.testing.assert_allclose(-logp[np.arange(len(y)),y].mean(),raw['pooled']['nll'])
            by.append(per_subject)
        group_res[name]=np.array(by).mean(0)
        np.testing.assert_allclose(group_res[name].mean(),meta['subject_accuracy'])
    pv={}
    for n in ('bp','attention','lda'):
        d=group_res['als']-group_res[n]; obs=abs(d.sum())
        count=0
        for mask in range(4096):
            signed=sum((-1 if mask & (1<<i) else 1)*di for i,di in enumerate(d))
            count+=abs(signed)>=obs-1e-12
        pv[n]=count/4096
        assert pv[n]==source['primary'][n]['p']
    adj=0
    for i,(n,p) in enumerate(sorted(pv.items(),key=lambda a:a[1])):
        adj=max(adj,min(1,(3-i)*p));assert adj==source['primary'][n]['holm']
    res={'raw_prediction_arrays_bit_exact':len(held.files)-2,'separately_fitted_model_artifacts_byte_identical':same_ckpt,
         'verified_model_artifact_hashes':hashes,'train_development_test_unique_record_ids':[len(x) for x in modalities.values()],
         'clustering_unit':'participant','cells_per_participant_class':4,'held_shape':[len(y),len(subj)],
         'all_per_class_and_subject_results_verified':True,'enumerations_per_contrast':4096}
    dump(archive/'verification.json',res)
    print(json.dumps(res))
if __name__=='__main__':main(*sys.argv[1:])
