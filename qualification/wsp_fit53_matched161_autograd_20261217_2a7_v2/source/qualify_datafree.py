"""Synthetic control qualification only; no saved model/world or scientific run."""
from pathlib import Path
import argparse,ast,hashlib,json,os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
from fractions import Fraction as F
import numpy as np
from evidence_io import save
from replay import update_difference
from verify_endpoint import region
from tensor_io import encode_f32,decode_f32
from reach_constraints import counterexamples,compile_choices
from environment_profile import collect

ROOT=Path(__file__).resolve().parents[1]
def source_pins():return {'source/'+p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'source').glob('*.py'))}

def main(with_torch,output):
    checks=[];synthetic_cost={};profile=None
    def check(name,condition):
        checks.append({'name':name,'pass':bool(condition)})
        if not condition:raise ValueError('data-free qualification: '+name)
    for path in sorted((ROOT/'source').glob('*.py')):ast.parse(path.read_bytes(),filename=str(path))
    check('all source AST parses',True)
    parsed=ast.parse((ROOT/'source/train_autograd.py').read_bytes())
    imports={node.module.split('.')[0] for node in ast.walk(parsed) if isinstance(node,ast.ImportFrom) and node.module}
    imports|={alias.name.split('.')[0] for node in ast.walk(parsed) if isinstance(node,ast.Import) for alias in node.names}
    check('training module imports no evaluator or compiler',not imports&{'original','replay','verify_endpoint','evidence_io','joint_curvature_compiler','evaluate_a3_after_bp'})
    stats={};check('migration exact tolerance accepted',update_difference(stats,'x',[2**-40],[0.]))
    check('migration nextafter above tolerance refused',not update_difference({},'x',[np.nextafter(2**-40,np.inf)],[0.]))
    check('migration rounded boundary exact-above refused',not update_difference({},'x',[2**-40],[-2**-94]))
    check('migration rounded boundary exact-below accepted',update_difference({},'x',[2**-40],[2**-94]))
    stats={};check('signed zero words counted though numerically equal',update_difference(stats,'x',[0.],[-0.]) and stats['x']['different_words']==1)
    toy={'network':{k:np.zeros(shape,np.float64).tolist() for k,shape in [('w1',(48,85)),('b1',(48,)),('w2',(4,48)),('b2',(4,))]},'qualification_only':True}
    raw,mapping=encode_f32(toy);decoded=decode_f32(raw)
    check('complete synthetic four-tensor F32 schema',len(raw)==17592 and sum(x['words'] for x in mapping)==4324 and set(decoded)=={'w1','b1','w2','b2'})
    refused=False
    try:decode_f32(raw+b'\0')
    except ValueError:refused=True
    check('trailing model byte refused',refused)
    masks=[[True,True,False,False,True,True],[True,False,False,False,True,True],[True,False,False,False,True,True]]
    def law(child):
        rewards=[[F(0) for _ in range(6)] for _ in range(3)]
        edges=[[None for _ in range(6)] for _ in range(3)];edges[0][1]=[(F(1),child,F(0))]
        return {'n':3,'masks':masks,'rewards':rewards,'edges':edges}
    laws={'independent':law(1),'learned':law(2)};laws['learned']['rewards'][1][4]=F(-1)
    w={'key':'synthetic','n':3,'offset':0,'root':0,'laws':laws,
       'teachers':{'root_selected':{l:[F(0)]*3 for l in laws}}}
    ce=counterexamples([w],{'synthetic':[1,4,4]},'root_selected',synthetic_cost)
    check('cross-law reachable union includes opposite-law negative',len(ce['counterexamples'])==1 and ce['counterexamples'][0]['state']==1)
    check('actual-law and union-law negatives distinguished',ce['negative_on_actual_law_reach']=={'independent':0,'learned':0} and ce['negative_on_union_reach']=={'independent':0,'learned':1})
    h=np.zeros((1,49),np.float64);h[0,-1]=1;mask=np.asarray([[True,False,False,False,True,True]])
    terminal={'n':1,'masks':mask.tolist(),'rewards':[[F(0),F(0),F(0),F(0),F(-1),F(-1)]],'edges':[[None]*6]}
    one={'key':'terminal','n':1,'offset':0,'root':0,'mask':mask,'robust_q':np.zeros((1,6)),
         'laws':{l:terminal for l in ('independent','learned')},'teachers':{'root_selected':{l:[F(0)] for l in ('independent','learned')}}}
    limit={'accumulated_states_per_arm':4096,'groups_per_problem':4096,'comparison_constraints':20480,'total_constraints':28673}
    payload,report=compile_choices([one],h,{0},'root_selected',synthetic_cost,limit,{})
    check('STOP zero-sum positive-margin obstruction distinguished',payload is None and report['status']=='positive_margin_terminal_zero_sum_obstruction')
    p={'hidden':h,'choices':[{'members':[0]}]};R=np.zeros(196);theta=R.copy();theta[-1]=1
    check('exact selected trust boundary accepted',region(theta,R,p)['pass'])
    theta[-1]=np.nextafter(1.,np.inf);check('exact selected trust nextafter refused',not region(theta,R,p)['pass'])
    if with_torch:
        import torch
        from train_autograd import scores,derivative_check,clip_ray
        profile=collect(True);H=torch.tensor(np.linspace(-.5,.5,98).reshape(2,49),dtype=torch.float64);H[:,-1]=1
        r=torch.zeros((4,49),dtype=torch.float64);t=torch.nn.Parameter(r.clone())
        probe=derivative_check(torch,t,H,synthetic_cost);check('six fixed genuine-autograd directions',probe['pass'])
        optimizer=torch.optim.Adam([t],lr=.001,betas=(.9,.999),eps=1e-8,weight_decay=0)
        optimizer.zero_grad(set_to_none=True);synthetic_cost['extra_synthetic_head_forwards']=1
        target=torch.tensor([0.,.2,-.3,.4,.1,-.1],dtype=torch.float64)
        before=t.detach().clone();loss=torch.sum((scores(torch,t,H)-target)**2)
        synthetic_cost['extra_synthetic_backward_calls']=1;loss.backward()
        check('synthetic nonzero target has nonzero finite gradient',bool(torch.isfinite(t.grad).all()) and bool(torch.any(t.grad!=0)))
        optimizer.step();check('synthetic Adam actually changes parameters',not bool(torch.equal(t.detach(),before)))
        with torch.no_grad():t.add_(100.)
        alpha=clip_ray(torch,t,r,H)
        check('synthetic Adam plus ray finite region',alpha<1 and float(torch.linalg.vector_norm(t-r))<=4 and float(torch.max(torch.abs(H@(t-r)[3])))<=1)
        check('Torch numerical profile stable',collect(True)==profile)
    result={'status':'PASS','checks':checks,'source_pins':source_pins(),'with_torch':with_torch,'trainer_profile':profile,
        'synthetic_cost':synthetic_cost,'real_saved_model_reads':0,'real_world_reads':0,'original_Actor_calls':0,
        'scientific_training_steps':0,'scientific_solver_calls':0,'scientific_entropy':0,
        'scope':'synthetic prerequisites only; no scientific model quality evidence'}
    path=Path(output).resolve()
    if path.parent!=ROOT:raise ValueError('qualification output root')
    save(path,result);print(json.dumps({'status':'PASS','checks':len(checks),'with_torch':with_torch}),flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--with-torch',action='store_true');a.add_argument('--output',required=True)
    x=a.parse_args();main(x.with_torch,x.output)
