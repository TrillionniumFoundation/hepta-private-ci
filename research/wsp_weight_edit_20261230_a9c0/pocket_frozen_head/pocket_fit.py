"""New numbered recovery study: eight matched families on exposed historical rows."""
import argparse
import json
from pathlib import Path
import platform
import time
import torch
import pocket_core as core
import pocket_optimizers as opt

PROBABILITIES = [.55,.70,.85,.95]
RATES = [.0001,.001,.01,.1]
MULTIPLIERS = [.25,.5,1.,2.]

def main(args):
    torch.set_num_threads(1)
    output = Path(args.output)
    output.mkdir(parents=True,exist_ok=False)
    data,pins = core.read_inputs(args.capture,args.binding,args.parent,args.child)
    source_pins = {str(p.resolve()):core.sha(p.read_bytes()) for p in
                   [Path(__file__),Path(core.__file__),Path(opt.__file__),Path(core.__file__).with_name('weight_artifact.py')]}
    protocol = {'schema':'hepta.wsp.pocket-matched-recovery.v2','run_id':output.name,
                'sample_role':'previously_exposed_historical_only','independent_future_evaluation':False,
                'fit_indices':list(range(16)),'selection_indices':list(range(16,24)),
                'retrospective_replay_indices':list(range(24,32)),
                'previous_fit_summaries_seen':True,'new_numbered_execution_after_storage_reset':True,
                'parent_sha256':core.PARENT_SHA,'child_sha256':core.CHILD_SHA,
                'input_pins':pins,'source_pins':source_pins,'probabilities':PROBABILITIES,
                'adam_rates':RATES,'pgd_multipliers':MULTIPLIERS,'gradient_steps_per_candidate':128,
                'ridge':opt.RIDGE,'ndu_beta':opt.BETA,'epsilon':1.,'radius_fraction':.99*.005,
                'same_effective_support':768,'fixed_scalar_B':True,'global_relative_limit':.0025,
                'selection_rule':'profile, no correct loss, CE/Brier nonincrease, logscore NDU gain >=1e-8; max NDU then index',
                'random_seed':2026123021,'permutation_seed':2026123031,'new_encoder_calls':0,
                'new_gpu_calls':0,'production_checkpoint_writes':0,'replay_atol':core.REPLAY_ATOL}
    core.save(output/'PROTOCOL.private.json',protocol)
    begun,cpu = time.monotonic(),time.process_time()
    hidden = core.forward_hidden(data,data['parent'],list(range(24)))
    initial = core.forward_tail(data,data['parent'],hidden)
    if float((initial-data['recorded_parent'][:24]).abs().max()) > core.REPLAY_ATOL:
        raise RuntimeError('actual parent replay differs from captured GPU path')
    h,s,y = hidden[:16].double(),initial[:16].double(),data['labels'][:16]
    parent_selection = core.metrics(initial[16:],data['labels'][16:24])
    radius = .99*.005*float(torch.linalg.vector_norm(core.effective(data,data['parent']).double()))
    permutation = torch.randperm(16,generator=torch.Generator().manual_seed(2026123031))
    random = torch.Generator().manual_seed(2026123021)
    rows = []
    def record(family,index,delta,diagnostics,eligible=True):
        adapter = core.with_delta(data,delta)
        actual = core.forward_tail(data,adapter,hidden)
        limits = core.budget(data,adapter)
        row = {'family':family,'index':index,'diagnostic_only':not eligible,
               'train':core.metrics(actual[:16],y),'selection':core.metrics(actual[16:],data['labels'][16:24]),
               'budget':limits,'solver':diagnostics}
        raw = adapter[core.KEY_A].numpy().astype('<f4').tobytes()
        name = '%s_%d.A.f32.bin'%(family,index)
        core.save(output/'candidates'/name,raw)
        row.update(A_file='candidates/'+name,A_sha256=core.sha(raw))
        v,b = row['selection'],parent_selection
        row['passes_research_selection'] = bool(eligible and limits['within_profile'] and
            v['correct'] >= b['correct'] and v['ce'] <= b['ce'] and v['brier'] <= b['brier'] and
            v['logscore_ndu_beta_0_1'] >= b['logscore_ndu_beta_0_1']+1e-8)
        rows.append(row)
    for index,probability in enumerate(PROBABILITIES):
        delta,free,info = opt.ridge_ball(h,s,y,radius,probability)
        record('direct',index,delta,dict(info,probability=probability))
        record('unconstrained_diagnostic',index,free,dict(info,probability=probability),False)
        retained,_,info = opt.ridge_ball(h,s,y,radius,probability,keep=s.argmax(-1)==y)
        record('retained_direct',index,retained,dict(info,probability=probability))
        shuffled,_,info = opt.ridge_ball(h,s,y[permutation],radius,probability)
        record('permuted_labels',index,shuffled,dict(info,probability=probability))
        noise = torch.randn(768,dtype=torch.float64,generator=random)
        noise *= torch.linalg.vector_norm(delta)/torch.linalg.vector_norm(noise)
        record('norm_matched_random',index,noise,{'reference':'direct_'+str(index)})
    for ndu in (False,True):
        for index,rate in enumerate(RATES):
            delta,info = opt.adam(h,s,y,radius,rate,ndu)
            record('NDU_Adam' if ndu else 'CE_Adam',index,delta,dict(info,rate=rate))
        for index,multiplier in enumerate(MULTIPLIERS):
            delta,info = opt.pgd(h,s,y,radius,multiplier,ndu)
            record('NDU_PGD' if ndu else 'CE_PGD',index,delta,dict(info,multiplier=multiplier))
    selections = {}
    for family in sorted({row['family'] for row in rows if not row['diagnostic_only']}):
        eligible = [row for row in rows if row['family']==family and row['passes_research_selection']]
        selections[family] = max(eligible,key=lambda r:(r['selection']['logscore_ndu_beta_0_1'],r['index'])) if eligible else None
    core.verify_pins(pins)
    core.verify_pins(source_pins)
    result = {'schema':'hepta.wsp.pocket-fit-result.v2','protocol_sha256':core.sha((output/'PROTOCOL.private.json').read_bytes()),
              'rows':rows,'parent_selection':parent_selection,'radius':radius,'selections':selections,
              'wall_seconds':time.monotonic()-begun,'cpu_seconds':time.process_time()-cpu,
              'torch_version':torch.__version__,'python':platform.python_version(),
              'new_candidate_evaluations':len(rows),'new_gradient_steps':16*128,
              'new_encoder_calls':0,'new_gpu_calls':0,'production_adoption':False,
              'retrospective_tail_evaluated_in_this_fit_process':False}
    core.save(output/'RESULT.private.json',result)
    core.save(output/'SELECTIONS.frozen.private.json',{'protocol_sha256':result['protocol_sha256'],
               'fit_result_sha256':core.sha((output/'RESULT.private.json').read_bytes()),'selections':selections})
    print(json.dumps({'run_id':output.name,'candidates':len(rows),'wall_seconds':result['wall_seconds'],
                     'selections':{k:None if v is None else {'index':v['index'],'selection':v['selection']} for k,v in selections.items()}}))

if __name__ == '__main__':
    main(core.input_arguments(argparse.ArgumentParser()).parse_args())
