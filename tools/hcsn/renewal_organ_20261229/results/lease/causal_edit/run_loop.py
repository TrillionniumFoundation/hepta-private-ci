"""Two online feedback-triggered revisions, from the released original on CPU."""
from pathlib import Path
import os
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',CUDA_VISIBLE_DEVICES='')
import sys,tempfile,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lease_setup import need,sha,load,HERE
from lease_clock_core import kernels,Score
from edit_data import load_solver,PINS,initial,pressure_rows,solve,review,reserve
from edit_ledger import Book,hashjson
from edit_gate import Gates

def run(source,compiler,reference):
    scripts=['lease_setup','lease_elapsed','lease_theta','lease_clock_core','lease_clock_guard',
             'edit_gate','edit_data','edit_ledger','run_loop']
    result=dict(protocol='hepta.feedback.restricted-shared-clock.v1',inputs=PINS,sampling=reserve(),
         scripts={p+'.py':sha((HERE/(p+'.py')).read_bytes())for p in scripts})
    alg,ref=load_solver(reference)
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        folder=Path(name)
        m,native,result['model']=load(source,compiler,folder)
        gate=Gates(folder);result['gate_controls']=gate.challenge()
        result['native_gates']=gate.stats
        seed=initial(m,ref);models=[seed]
        rc,samples,checks=pressure_rows(seed,native,ref)
        machine=alg.Clock(seed,samples)
        k,mass=kernels(seed)
        init=[Score(k,mass,v,j).assess(rc,.02)['robust'] for j,v in enumerate(seed.readout[4:6])]
        need(min(init)>0,'seed lacks protected region')
        result['training']=dict(model=seed.identity,front=ref['features'],spec=ref['spec'],
                              radius=.02,lower=init,guard=checks,calls=native.calls)
        db=Book(folder/'state.sqlite',native,seed,gate)
        accepted=[];chain='0'*64;archive=.02
        for step,arrival in enumerate([.05,.5],1):
            root=models[-1];begin=native.calls
            episode=db.probe(step,root,arrival)
            j=episode['index']
            r=episode['measured_radius']
            need(r>archive,'not a new pressure')
            print('observed',step,episode['history'],j,r,file=sys.stderr,flush=True)
            items,details=solve(alg,machine,root,j,r,episode)
            commitment=hashjson(details)
            plan=folder/('plan'+str(step)+'.json')
            with plan.open('x')as stream:json.dump(details,stream,sort_keys=True)
            print('recomputed',details['rounds'],details['constraints'],commitment,file=sys.stderr,flush=True)
            ledger=folder/'attempts.jsonl'
            tests,signals=review(root,items,gate,samples[0],r,step,native,episode,archive,step-1,rc,k,mass)
            print('held',[(x['name'],x['held'],x['reject_mask'])for x in tests],file=sys.stderr,flush=True)
            need(commitment==hashjson(json.loads(plan.read_bytes()))==hashjson(details),'changed candidate after review')
            chain=db.adopt(root,items,tests,step,ledger,chain)
            new=items[-1][1]
            branch=db.revisit(step,episode,root,new)
            models.append(new)
            stats=db.audit()
            accepted.append(dict(episode={k:v for k,v in episode.items()if k not in ['scores','observation']},
                before=archive,recompute=details,pre_holdout_commit=commitment,evaluation=tests,held_banks=signals,
                ledger=branch,cold_check=stats,historical_row_count=step,stage_calls=native.calls-begin))
            archive=r
        result['stages']=accepted
        result['lifecycle']=db.final(models,episode)
        verified='0'*64
        lines=ledger.read_text().splitlines()
        for line in lines:
            entry=json.loads(line)
            need(entry['previous']==verified,'evidence sequence')
            verified=hashjson(entry)
        need(len(lines)==6 and chain==verified,'attempt logs')
        result['evidence_chain']=chain
        result['stage_conclusions']=dict(attempts=len(lines),deployed=2,refused=4,
               changed_f32_entries=sum(x['evaluation'][2]['delta_words'] for x in accepted),
               changed_output_rows=[x['episode']['index']+4 for x in accepted],
               upper_issued_bytes=2*71*4)
        need(native.calls%376==0,'account')
        result['affine_native_calls']=native.calls
        result['executed_model_events']=native.calls//376
    return result
if __name__=='__main__':
    if len(sys.argv) not in (3,4):raise SystemExit('python3 -IB run_loop.py SOURCE_TREE HEPTA_ROOT [LEASE_ROOT]')
    print(json.dumps(run(sys.argv[1],sys.argv[2],sys.argv[3] if len(sys.argv)==4 else HERE.parent),
                     indent=2,sort_keys=True,allow_nan=False))
