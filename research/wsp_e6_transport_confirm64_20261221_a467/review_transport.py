"""Read-only independent input/support/stationarity review of eight fixed heads."""
from pathlib import Path
import gzip
import hashlib
import json
import os
import resource
import sys
import time
import numpy as np

HERE=Path(__file__).resolve().parent
WORKSPACE=HERE.parents[1]
FIT=WORKSPACE/'representation_transport_20261221_a467/run_v1'
BP=WORKSPACE/'full_mlp_bp_20261221_a467'
EXPECTED='742b34a8453e3b6d200d55330d18e230a262f4d9b53485f249db01965aa57c0c'


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def checked(path,identity):
    raw=path.read_bytes()
    assert pin(raw)=={k:identity[k] for k in ('bytes','sha256')},str(path)
    return raw


def same_words(a,b):
    return np.array_equal(np.asarray(a,dtype='<f8').view('<u8'),np.asarray(b,dtype='<f8').view('<u8'))


def run():
    assert all(os.environ.get(k)=='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'))
    resource.setrlimit(resource.RLIMIT_CPU,(120,125))
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    start,cpu=time.monotonic(),time.process_time()
    raw=(FIT/'PROTOCOL.json').read_bytes();assert pin(raw)['sha256']==EXPECTED
    p=json.loads(raw);result=json.loads((FIT/'RESULT.json').read_text())
    assert result['completed'] and result['protocol']==pin(raw)
    checked(FIT.parent/'run.py',p['source_code'])
    checked(BP/'DATASET.json',p['inputs']['dataset'])
    for name,identity in p['inputs']['reader_sources'].items():checked(BP/name,identity)
    checked(BP/'run_v1/PROTOCOL.json',p['inputs']['teacher_fit_protocol'])
    checked(BP/'run_v1/RESULT.json',p['inputs']['teacher_fit_result'])
    sys.path.insert(0,str(BP));import train
    index,parent,x,_,mask,oldout,counts=train.open_dataset(BP/'DATASET.json')
    assert len(counts)==177 and len(x)==76984 and all(w['group']=='development177' for w in index['worlds'])
    base={k:np.asarray(v,dtype=np.float64) for k,v in parent['network'].items()}
    hidden=np.array([np.tanh(base['w1']@row+base['b1']) for row in x])
    scalar=np.array([base['w2']@h+base['b2'] for h in hidden])
    assert same_words(scalar,oldout)
    h=np.column_stack((hidden,np.ones(len(hidden))))
    theta0=np.column_stack((base['w2'],base['b2'])).T
    weight=np.concatenate([np.full(int(n),1/(177*int(n))) for n in counts])
    gram=h.T@(weight[:,None]*h);initial=h@theta0
    expected_names={'transport_'+t+'_'+r for t in p['teachers'] for r,_ in p['ridges']}
    assert set(result['arms'])==expected_names and len(expected_names)==8
    reports={};teacher_calls=0
    for teacher_name in p['teachers']:
        item=p['inputs']['teachers'][teacher_name]
        teacher=json.loads(checked(Path(item['file']),item))
        tn={k:np.asarray(v,dtype=np.float64) for k,v in teacher['network'].items()}
        y=np.array([tn['w2']@np.tanh(tn['w1']@row+tn['b1'])+tn['b2'] for row in x])
        teacher_calls+=len(x);rhs=h.T@(weight[:,None]*(y-initial))
        base_error=float(np.sum(weight[:,None]*(initial-y)**2))
        for ridge_name,lam in p['ridges']:
            name='transport_'+teacher_name+'_'+ridge_name
            model=json.loads(checked(FIT/name/'MODEL.json',result['arms'][name]['model']))
            assert {k:v for k,v in model.items() if k!='network'}=={k:v for k,v in parent.items() if k!='network'}
            net={k:np.asarray(v,dtype=np.float64) for k,v in model['network'].items()}
            assert same_words(net['w1'],base['w1']) and same_words(net['b1'],base['b1'])
            assert all(v.shape==base[k].shape and np.isfinite(v).all() for k,v in net.items())
            theta=np.column_stack((net['w2'],net['b2'])).T;delta=theta-theta0
            residual=(gram+lam*np.eye(49))@delta-rhs
            maximum=float(np.max(np.abs(residual)))
            assert maximum<1e-10*(1+float(np.max(np.abs(rhs))))
            predicted=h@theta
            objective=float(np.sum(weight[:,None]*(predicted-y)**2)+lam*np.sum(delta*delta))
            assert objective<=base_error+1e-10
            reports[name]=dict(model=result['arms'][name]['model'],frozen_W1_b1_word_equal=True,
                analytic_core_equal=True,finite_correct_shapes=True,stationarity_max_abs=maximum,
                objective=objective,unedited_objective=base_error,solver_calls=0)
    assert pin((FIT/'PROTOCOL.json').read_bytes())==pin(raw)
    output=dict(completed=True,source=pin(Path(__file__).read_bytes()),protocol=pin(raw),
        fit_result=pin((FIT/'RESULT.json').read_bytes()),arms=reports,
        source_and_all_dataset_inputs_verified=True,worlds=177,states=len(x),
        E6_output_word_differences=0,parent_full_MLP_forward_rows=len(x),
        teacher_full_MLP_forward_rows=teacher_calls,model_solves=0,new_fit_steps=0,
        new_worlds=0,quality_admission=False,
        scope='Numerical stationarity and immutable support review only; no exact-arithmetic optimality or generalization claim',
        CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start)
    with (HERE/'TRANSPORT_INDEPENDENT_REVIEW.json').open('x') as f:json.dump(output,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps({k:output[k] for k in ('completed','worlds','states','CPU_seconds','wall_seconds')}),flush=True)


if __name__=='__main__':run()
