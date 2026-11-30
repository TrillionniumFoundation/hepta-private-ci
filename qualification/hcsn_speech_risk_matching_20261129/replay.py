"""Independently verify saved holdout results and continuous-contract matching identities."""
import argparse
from collections import OrderedDict
import hashlib
import io
import json
from pathlib import Path
import pickle
import zipfile

import numpy as np
from scipy.special import logsumexp


ARMS=("credit_loss","raw_put","matched_put","matched_permuted")
SEEDS=(71,137,263)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def view(storage, offset, size, stride, *extra):
    data,dt=storage
    return np.ndarray(size,dt,buffer=data,offset=offset*dt.itemsize,strides=tuple(n*dt.itemsize for n in stride)).copy()


class TensorReader(pickle.Unpickler):
    def __init__(self, data, archive, prefix):
        super().__init__(io.BytesIO(data));self.archive=archive;self.prefix=prefix
    def find_class(self,module,name):
        return {("collections","OrderedDict"):OrderedDict,("torch._utils","_rebuild_tensor_v2"):view,
                ("torch","FloatStorage"):np.dtype('<f4'),("torch","DoubleStorage"):np.dtype('<f8')}[(module,name)]
    def persistent_load(self,key):
        typ,dt,slot,device,sz=key
        assert typ=="storage" and device=="cpu" and str(slot).isdigit()
        raw=self.archive.read(self.prefix+"/data/"+str(slot))
        assert len(raw)==dt.itemsize*sz
        return raw,dt


def tensors(path):
    with zipfile.ZipFile(path) as z:
        f=next(n for n in z.namelist() if n.endswith('/data.pkl'));prefix=f.split('/')[0]
        assert z.read(prefix+'/byteorder')==b'little'
        return TensorReader(z.read(f),z,prefix).load()


def run(paths):
    rows=[];matches=[];pairs=[];seeds=[]
    for seed,root in zip(SEEDS,paths):
        report=json.loads((root/"result.json").read_text());assert report['seed']==seed
        seal=json.loads((root/"pre_held_seal.json").read_text())
        moments=np.load(root/"calibration_moments.npy",allow_pickle=False)
        assert sha(root/"calibration_moments.npy")==report["calibration"]["matrix_sha256"]
        assert np.linalg.eigvalsh(moments).min()>-1e-12 and np.allclose(moments,moments.transpose(0,1,3,2))
        ids=np.load(root/"training_ids.npy",allow_pickle=False)
        assert np.array_equal(ids,np.random.default_rng(seed+10000).integers(0,6600,(48,24),dtype=np.int64))
        assert sha(root/"training_ids.npy")==report['indices_sha256']
        hits={};nll={};states={}
        for arm in ARMS:
            row=report['arms'][arm];weight=root/(arm+'.pt')
            assert sha(weight)==row['weights_sha256']==seal[arm]['weights_sha256']
            states[arm]=tensors(weight)
            held_risk=np.load(root/(arm+'_held_risk.npy'),allow_pickle=False)
            assert sha(root/(arm+'_held_risk.npy'))==row['held_risk_sha256']
            rms=float(np.sqrt(np.mean(held_risk.astype(float)**2)));assert abs(rms-row['held_final_risk_rms'])<1e-10
            path=root/(arm+'_held.npz');assert sha(path)==row['prediction_sha256']
            with np.load(path,allow_pickle=False) as p:
                z=p['logits'].astype(float);y=p['label'];pred=p['predicted']
                assert np.array_equal(y,np.repeat(np.arange(10),220)) and np.array_equal(z.argmax(1),pred)
            hits[arm]=(z.argmax(1)==y);nll[arm]=float((logsumexp(z,axis=1)-z[np.arange(len(y)),y]).mean())
            assert abs(hits[arm].mean()-row['accuracy'])<1e-14 and abs(nll[arm]-row['nll'])<1e-10
            rows.append({'seed':seed,'arm':arm,'correct':int(hits[arm].sum()),'accuracy':hits[arm].mean(),'nll':nll[arm],
                         'held_rms':rms,'train_rms':row['train_final_risk_rms'],'fit_seconds':row['fit_seconds'],
                         'charged_seconds':row['charged_with_auxiliary_fit_capture_and_corpus']})
        for layer in range(2):
            prefix='cells.'+str(layer)+'.'
            credit=states['credit_loss'][prefix+'loss_quotes'].astype(float)
            raw=states['raw_put'][prefix+'loss_quotes'].astype(float)
            for arm in ('matched_put','matched_permuted'):
                state=states[arm];q=state[prefix+'loss_quotes'].astype(float);m=state[prefix+'reference_moments']
                assert np.array_equal(q,raw if arm=='matched_put' else raw[:,[2,0,3,1]])
                assert np.array_equal(credit,state[prefix+'credit_table']) and np.array_equal(m,moments[layer])
                gains=[];res=[]
                for u in np.linspace(0,1,101):
                    M=(1-u)*m[0]+u*m[1];c=(1-u)*credit[0]+u*credit[1];v=(1-u)*q[0]+u*q[1]
                    g=np.sqrt((c@M@c)/(v@M@v));gains.append(g);ratio=(g*v)@M@(g*v)/(c@M@c)
                    res.append(abs(ratio-1))
                recorded=report['arms'][arm]['reference_checks'][layer]
                assert abs(min(gains)-recorded['min_gain'])<1e-10 and abs(max(gains)-recorded['max_gain'])<1e-10
                assert max(res)<1e-12
                matches.append({'seed':seed,'arm':arm,'layer':layer,'gain_min':min(gains),'gain_max':max(gains),'max_rel':max(res)})
        for comp in ('matched_permuted','credit_loss','raw_put'):
            diff=hits['matched_put'].astype(int)-hits[comp].astype(int)
            reported=report['paired_matched_minus'][comp]
            assert int(diff.sum())==reported['correct_difference'] and abs(nll['matched_put']-nll[comp]-reported['nll_delta'])<1e-10
            pairs.append({'seed':seed,'comparator':comp,'correct_difference':int(diff.sum()),
                          'matched_only':int((diff>0).sum()),'comp_only':int((diff<0).sum()),'nll_delta':nll['matched_put']-nll[comp]})
        def beats(comp):
            return bool(hits['matched_put'].sum()>hits[comp].sum() and nll['matched_put']<=nll[comp])
        shape=beats('matched_permuted');strong=shape and beats('credit_loss')
        assert shape==report['shape_gate_for_seed'] and strong==report['strong_gate_for_seed']
        seeds.append({'seed':seed,'shape_pass':shape,'strong_pass':strong,'parent_calibration':report['calibration']})
    return {'rows':rows,'matching':matches,'pairs':pairs,'seeds':seeds,'all_shape':all(s['shape_pass'] for s in seeds),
            'all_strong':all(s['strong_pass'] for s in seeds)}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('paths',nargs=3,type=Path)
    print(json.dumps(run(parser.parse_args().paths),indent=2,allow_nan=False))
