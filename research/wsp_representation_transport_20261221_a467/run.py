# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Development-only closed-form transport of four frozen BP readouts to E6."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import numpy as np

TEACHERS=('adam_lr1e3_step1000','adam_lr1e3_step5000','adam_lr3e4_step1000','adam_lr3e4_step5000')
RIDGES=(('ridge1e6',1e-6),('ridge1e3',1e-3))


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())


def save(path,value):
    raw=value if isinstance(value,bytes) else (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    with path.open('xb') as f:f.write(raw)
    if path.read_bytes()!=raw:raise RuntimeError('Incomplete write')
    return pin(raw)


def input_identity(args):
    root=args.bp_root;result=json.loads((root/'run_v1/RESULT.json').read_text())
    if not result['completed']:raise ValueError('Incomplete teachers')
    teachers={}
    for name in TEACHERS:
        path=root/'run_v1'/name/'MODEL.json';raw=path.read_bytes()
        if pin(raw)!=result['arms'][name]['model']:raise ValueError('Teacher changed')
        teachers[name]={'file':str(path.resolve()),**pin(raw)}
    return dict(dataset=pin((root/'DATASET.json').read_bytes()),reader_sources={name:pin((root/name).read_bytes()) for name in ('train.py','network.py')},
        teacher_fit_protocol=pin((root/'run_v1/PROTOCOL.json').read_bytes()),teacher_fit_result=pin((root/'run_v1/RESULT.json').read_bytes()),teachers=teachers)


def freeze(args):
    identity=input_identity(args);args.output.mkdir(parents=True,exist_ok=False)
    protocol=dict(schema='hepta.readout-representation-transport.v1',inputs=identity,source_code=pin(Path(__file__).read_bytes()),
        teachers=list(TEACHERS),ridges=list(RIDGES),worlds=177,allowed_split='development177 only',
        objective='equal-world and within-world uniform squared raw-logit imitation plus lambda times squared change from E6 readout',
        closed_form='Delta=(H0^T D H0+lambda I)^-1 H0^T D (Yteacher-H0 Theta0)',
        H0='exact scalar E6 tanh representation plus constant bias coordinate',editable='all W2/b2 196 F64 parameters; W1/b1 and analytic core fixed',
        target='all four raw outputs, retaining coupled Call/Put semantics from sigmoid fourth output',norm_constraint=None,
        selection='all eight fixed candidates retained; no validation/confirmation selection',
        relation_to_ASPIRE='Adaptation of local covariance reconstruction to representation transport; not reproduction of full pruning/distillation pipeline',
        teacher_selection_scope='All four already-frozen BP models, no choice based on test ranking',
        cost_scope='Existing teacher BP counted separately; new stage has no neural backward or optimizer steps',
        population_claim=False,production_adoption=False,CPU_cap_seconds=300,wall_cap_seconds=360,memory_cap_bytes=2*1024**3,BLAS_threads=1)
    save(args.output/'PROTOCOL.json',protocol);print(json.dumps(pin((args.output/'PROTOCOL.json').read_bytes())),flush=True)


def actions(logits,mask):
    p=1/(1+np.exp(-np.clip(logits[:,3],-700,700)))
    q=np.column_stack((np.zeros(len(logits)),logits[:,:3],1-2*p,2*p-1))
    return np.argmax(np.where(mask,q,-np.inf),axis=1).astype('u1')


def run(args):
    for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
        if os.environ.get(name)!='1':raise ValueError('Single thread required')
    resource.setrlimit(resource.RLIMIT_CPU,(300,305));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('Frozen wall cap')));signal.alarm(360)
    start,cpu=time.monotonic(),time.process_time();raw=(args.output/'PROTOCOL.json').read_bytes()
    if pin(raw)['sha256']!=args.protocol_sha256:raise ValueError('Protocol changed')
    protocol=json.loads(raw)
    if protocol['source_code']!=pin(Path(__file__).read_bytes()) or protocol['inputs']!=input_identity(args):raise ValueError('Frozen source/input changed')
    sys.path.insert(0,str(args.bp_root.resolve()));import train
    index,parent,x,targets,mask,oldout,counts=train.open_dataset(args.bp_root/'DATASET.json')
    del targets
    if len(x)!=76984 or len(counts)!=177:raise ValueError('Wrong development split')
    net={k:np.asarray(v,dtype=np.float64) for k,v in parent['network'].items()}
    hidden=np.array([np.tanh(net['w1']@row+net['b1']) for row in x])
    parent_scalar=np.array([net['w2']@h+net['b2'] for h in hidden])
    differences=int(np.count_nonzero(parent_scalar.view(np.uint64)!=oldout.view(np.uint64)))
    if differences:raise ArithmeticError('E6 raw-word mismatch')
    h=np.column_stack((hidden,np.ones(len(hidden))));theta0=np.vstack((net['w2'].T,net['b2']))
    w=np.concatenate([np.full(int(n),1/(177*int(n))) for n in counts]);gram=h.T@(w[:,None]*h)
    initial=h@theta0;parent_actions=actions(parent_scalar,mask)
    result=dict(completed=False,protocol=pin(raw),worlds=177,states=len(x),parent_output_word_differences=differences,
        new_BP_steps=0,new_optimizer_steps=0,new_teacher_MLP_forward_rows=0,parent_MLP_forward_rows=len(x),cached_head_forward_rows=0,
        teacher_existing_fit_cost=json.loads((args.bp_root/'run_v1/RESULT.json').read_text())['cost'],arms={},production_adoption=False)
    for teacher_name in TEACHERS:
        item=protocol['inputs']['teachers'][teacher_name];teacher=json.loads(Path(item['file']).read_text())
        tn={k:np.asarray(v,dtype=np.float64) for k,v in teacher['network'].items()}
        y=np.array([tn['w2']@np.tanh(tn['w1']@row+tn['b1'])+tn['b2'] for row in x])
        result['new_teacher_MLP_forward_rows']+=len(x);rhs=h.T@(w[:,None]*(y-initial));ta=actions(y,mask)
        base_error=float(np.sum(w[:,None]*(initial-y)**2))
        for ridge_name,lam in RIDGES:
            name='transport_'+teacher_name+'_'+ridge_name;begin,t0=time.monotonic(),time.process_time()
            a=gram+lam*np.eye(49);chol=np.linalg.cholesky(a)
            delta=np.linalg.solve(chol.T,np.linalg.solve(chol,rhs));independent=np.linalg.solve(a,rhs)
            theta=theta0+delta
            if not np.isfinite(theta).all():raise ArithmeticError('Nonfinite transport')
            condition=float(np.linalg.cond(a));residual=float(np.max(np.abs(a@delta-rhs)));solver_delta=float(np.max(np.abs(delta-independent)))
            if residual>1e-10*(1+float(np.max(np.abs(rhs)))) or solver_delta>1e-7*(1+float(np.max(np.abs(delta)))):raise ArithmeticError('Linear solve check failed')
            model=copy.deepcopy(parent);model['network']['w2']=theta[:48].T.tolist();model['network']['b2']=theta[48].tolist()
            folder=args.output/name;folder.mkdir(exist_ok=False);model_pin=save(folder/'MODEL.json',model)
            restored=json.loads((folder/'MODEL.json').read_text());rn={k:np.asarray(v,dtype=np.float64) for k,v in restored['network'].items()}
            if not np.array_equal(rn['w1'].view(np.uint64),net['w1'].view(np.uint64)) or not np.array_equal(rn['b1'].view(np.uint64),net['b1'].view(np.uint64)):raise ArithmeticError('Frozen representation changed')
            out=np.array([rn['w2']@row+rn['b2'] for row in hidden]);result['cached_head_forward_rows']+=len(x)
            reconstructed=float(np.sum(w[:,None]*(out-y)**2));penalty=float(lam*np.sum(delta*delta));ca=actions(out,mask)
            if reconstructed+penalty>base_error+1e-10:raise ArithmeticError('Convex objective did not improve')
            info=dict(teacher=teacher_name,lambda_ridge=lam,model=model_pin,parameters_edited=196,actual_changed_words=int(np.count_nonzero(theta.view(np.uint64)!=theta0.view(np.uint64))),
                delta_l2=float(np.linalg.norm(delta)),unreconstructed_logit_SSE=base_error,reconstructed_logit_SSE=reconstructed,regularization_penalty=penalty,
                teacher_action_disagreements=int(np.count_nonzero(ca!=ta)),E6_action_changes=int(np.count_nonzero(ca!=parent_actions)),
                KKT_residual_max_abs=residual,independent_solver_parameter_max_abs_difference=solver_delta,condition_number=condition,
                CPU_seconds=time.process_time()-t0,wall_seconds=time.monotonic()-begin,quality_admission=False)
            save(folder/'RESULT.json',info);save(folder/'DEVELOPMENT_ACTIONS.u8',ca.tobytes());result['arms'][name]=info
            print(json.dumps({'arm':name,'SSE':reconstructed,'norm':info['delta_l2'],'teacher_action_disagreements':info['teacher_action_disagreements']}),flush=True)
    result.update(completed=True,CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save(args.output/'RESULT.json',result);print(json.dumps({'completed':True,'CPU_seconds':result['CPU_seconds'],'wall_seconds':result['wall_seconds']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=('freeze','run'));parser.add_argument('--bp-root',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--protocol-sha256')
    args=parser.parse_args();{'freeze':freeze,'run':run}[args.phase](args)
