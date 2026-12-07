"""Check local Jacobian gains with feasible finite state perturbations."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

from recurrent_trace import forward
from verify_trace import assets
from probe_mesh import promoted_model
from robust_head import views
from study_v2 import ARMS,one_thread,sha,write


def run(memory,output):
    one_thread()
    output.mkdir(parents=True,exist_ok=False)
    began=time.perf_counter()
    manifest=json.loads((memory/'MANIFEST.json').read_text())
    assert sha(memory/'jacobians.npz')==manifest['jacobians.npz']
    jacobians=np.load(memory/'jacobians.npz',allow_pickle=False)
    params,tables,table_manifest=assets(860201)
    signal=views(880003,128)['id'][0].astype(float)
    rows=[]
    for arm in ARMS:
        model=promoted_model(arm,.025,tables,table_manifest)
        for index in (0,17):
            before=forward(model,params,signal[index:index+1,:30],dtheta=0.)['state']
            states=before.shape[-1]
            for gap in (0,20,40):
                tail=np.concatenate((np.zeros((1,gap,5)),signal[index:index+1,30:]),axis=1)
                matrix=jacobians[f'{arm}__index{index}__gap{gap}']
                direction=np.zeros(before.size)
                if arm=='tanh':
                    column=int(np.argmax(abs(matrix).sum(axis=0)))
                    direction[column]=1. if before.ravel()[column]<0 else -1.
                    epsilon=1e-4
                    pair=None
                else:
                    best,pair=-1.,None
                    for pop in range(8):
                        block=matrix[:,pop*states:(pop+1)*states]
                        for donor in range(states):
                            if before[0,pop,donor]<=1e-5:continue
                            values=abs(block-block[:,donor,None]).sum(axis=0)/2
                            receiver=int(np.argmax(values))
                            if values[receiver]>best:
                                best=float(values[receiver]);pair=(pop,donor,receiver)
                    if pair is None:raise ArithmeticError('no feasible probability transfer')
                    pop,donor,receiver=pair
                    direction[pop*states+donor]=-.5
                    direction[pop*states+receiver]=.5
                    epsilon=min(1e-4,.1*float(before[0,pop,donor]))
                predicted=matrix@direction
                exact_gain=float(abs(predicted).sum())
                base=forward(model,params,tail,state=before,dtheta=0.)['state']
                tests=[]
                for eps in (epsilon,epsilon/10):
                    perturbed=before+eps*direction.reshape(before.shape)
                    if arm!='tanh' and perturbed.min()<0:
                        raise ArithmeticError('finite state perturbation is not feasible')
                    state=forward(model,params,tail,state=perturbed,dtheta=0.)['state']
                    actual=(state-base).ravel()/eps
                    tests.append({'epsilon':eps,'measured_l1_gain':float(abs(actual).sum()),
                        'derivative_l1_error':float(abs(actual-predicted).sum())})
                if min(r['derivative_l1_error'] for r in tests)>2e-5:
                    raise ArithmeticError('finite feasible state perturbation disagrees with tangent')
                rows.append({'arm':arm,'index':index,'gap_seconds':gap*.025,
                    'feasible_donor_receiver':pair,'predicted_l1_gain':exact_gain,'differences':tests})
    write(output/'RESULTS.json',{'scope':'local feasible finite perturbation, not global contraction',
        'source_sha256':sha(Path(__file__)),'memory_manifest_sha256':sha(memory/'MANIFEST.json'),
        'rows':rows,'seconds':time.perf_counter()-began,'confirmation_accessed':False,'passed':True})
    print(json.dumps({'cases':len(rows),'passed':True,'hcsn':[r for r in rows if r['arm']=='hcsn']}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('memory','output'):
        parser.add_argument('--'+name,required=True,type=Path)
    args=parser.parse_args()
    run(args.memory,args.output)
