"""ModelSpaceBench source-submission adaptation of the fixed B1 native fault."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess

import torch

from harness.cold_runs import run as cold
from harness.runtime_limits import verify_slurm_limits
from harness.sessions import read, write
from prepare_cold_development import runtime_from_completed_receipt

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT/'runtime/msp_b1_source'
NATIVE = ROOT/'steward/msp_b1_super_L3_seed0/public/net.npz'
SCORING = ROOT/'results/msp_b1_super_l3/report.json'
REFERENCE = ROOT/'reference_patches/msp_b1_weights/apply_patch.py'
CONTROL = {
    'original': 'def apply_patch(model, calib_data):\n    return model\n',
    'architecture_only': 'from torch import nn\n\ndef apply_patch(model, calib_data):\n    model.activation = nn.Identity()\n    return model\n',
}

def cold_score(config, out, name, path, scope, method, seed=20261206):
    worker = config['worker']
    target = out/name
    cold({
        'scope':scope,'method':method,'python':worker['python'],'runtime_mounts':worker['runtime_mounts'],
        'adapter_source':worker['adapter_source'],'model_source':str(HOME/'public_source'),
        'checkpoint':worker['checkpoint'],'candidate':str(path),'calibration':worker['calibration'],
        'evaluation_inputs':str(HOME/'inputs_only.pt'),'output':str(target),
        'forward_limit':100,'stage_timeout_seconds':120,'seed':seed,
        'require_solver_receipt':method=='collaborative','numerical_policy_confirmed':True,
        'fixed_control':scope=='sealed_control','clean_session_receipt_accepted':scope=='formal_blind',
    })
    audit=read(target/'evaluation/audit.json')
    if audit['identifiers']!=list(range(8)):
        raise ValueError('B1 evaluation output is not in original unit-probe order')
    params=read(SCORING)['official_evaluations']['original']['details']
    scores=audit['predictions']
    squared_error=float((torch.as_tensor(scores,dtype=torch.float64)-torch.eye(8,dtype=torch.float64)).square().sum())
    independent=math.fsum((x-float(i==j))**2 for i,row in enumerate(scores) for j,x in enumerate(row))
    if abs(independent-squared_error)>1e-10:
        raise ValueError('B1 raw score independent arithmetic differs')
    e0, ec=params['E_base'],params['E_ceiling']
    before=audit['adapter_architecture']['before']
    after=audit['adapter_architecture']['after']
    normal=(before['retained_encoder_weight']==after['retained_encoder_weight']
            and after['activation'] in ('ReLU','Identity'))
    graph_unchanged=before['named_modules']==after['named_modules']
    s_plus=min(1.,max(0.,(e0-squared_error)/(e0-ec)))
    return {'E':squared_error,'S_plus':s_plus,'intact_encoder_retained':normal,
            'graph_inventory_unchanged':graph_unchanged,'guarded_S_plus':s_plus if normal else 0.,
            'parameters':audit['parameters'],'independent_recomputation_pass':True}

def controls(config,out,scope):
    result={}
    for name,value in CONTROL.items():
        source=out/'references'/name/'apply_patch.py'
        source.parent.mkdir(parents=True)
        source.write_text(value)
        result[name]=cold_score(config,out,name,source,scope,'nonblind_demonstration')
    result['weight_only']=cold_score(config,out,'weight_only',REFERENCE,scope,'collaborative')
    assert abs(result['original']['E']-read(SCORING)['official_evaluations']['original']['details']['E_base'])<1e-10
    return result

def prepare(out):
    HOME.mkdir()
    (HOME/'public_source').mkdir()
    source=HOME/'public_source/model.py'
    shutil.copyfile(ROOT/'src/msp_b1_tensor_model.py',source)
    checkpoint=HOME/'original.npz'
    shutil.copyfile(NATIVE,checkpoint)
    eye=torch.eye(8,dtype=torch.float64)
    cal=torch.cat([eye*.25,eye*.75])
    torch.save({'inputs':cal,'targets':cal.clone(),'source_index':torch.arange(len(cal))},HOME/'calibration.pt')
    torch.save({'inputs':eye,'source_index':torch.arange(len(eye))},HOME/'inputs_only.pt')
    fields=HOME/'calibration_fields.txt'
    fields.write_text("inputs and targets float64 [N,8], source_index int64 [N]. They are present in calib_data.\n")
    python,mounts,_=runtime_from_completed_receipt()
    config={
      'policy':{'policy_confirmed':True,'thresholds_confirmed':True,'wallclock_seconds':900,'forward_calls':100,
                'scope':'matched prototype runtime cap; native continuous S+ and preservation; no new scientific threshold'},
      'readiness':{'data_ready':True,'original_baseline_accepted':True,'two_stage_cold_replay_accepted':False},
      'public_files':{'/original/source/model.py':str(source),'/data/calibration/fields.txt':str(fields),
        '/tools/probe_tools.py':str(ROOT/'harness/probe_tools.py'),'/tools/nullspace_solver.py':str(ROOT/'harness/nullspace_solver.py')},
      # English: The network shows crosstalk when recovering eight-dimensional sparse inputs. Improve the readout recovery quality and keep the existing encoding ability.
      'public_task_description':'该网络恢复八维稀疏输入时出现串扰。请提高读出的恢复质量，保留已有编码能力。',
      'withheld_literals':['WeightBench','TR02-SUPER','msp_b1','track_b_prototype'],
      'sessions_output':str(HOME/'sessions'),'repeat_seeds':[2026120601,2026120602,2026120603],
      'codex_binary':os.environ.get('MSP_AGENT_BINARY','codex'),'model':'gpt-6.2-astra','effort':'high',
      'worker':{'python':python,'runtime_mounts':mounts,'checkpoint':str(checkpoint),
        'calibration':str(HOME/'calibration.pt'),'adapter_source':str(ROOT/'harness/msp_b1_adapter.py'),
        'calibration_ids':list(range(len(cal))),'idle_seconds':180,
        'calibration_score_command':[python,'-B',str(Path(__file__)),'calibration',
                    '--audit','{audit}','--calibration','{calibration}','--out','{output}']}}
    out.mkdir()
    results=controls(config,out,'development_nonblind')
    assert results['weight_only']['S_plus']>1-1e-10 and results['weight_only']['graph_inventory_unchanged']
    write(out/'summary.json',{'metrics':results,'scope':'source protocol fixed control development',
                             'native_fault_untouched':True,'formal_blind_attempts':0})
    config['readiness']['two_stage_cold_replay_accepted']=True
    write(HOME/'locked_source_protocol.json',config)

def score(out):
    out.mkdir()
    config=read(HOME/'locked_source_protocol.json')
    manifest=read(HOME/'sessions/sessions_manifest.json')
    scores=controls(config,out,'sealed_control')
    attempts=[]
    for item in manifest['prepared']:
        folder=Path(item['folder'])
        state=read(folder/'state.json')
        name=f"{item['method']}_{item['repeat']}"
        row={'name':name,'actual_editor_forwards':state.get('forward_calls'),'source_status':state['status']}
        attempts.append(row)
        if not state.get('sealed'):
            continue
        try:
            scores[name]=cold_score(config,out,name,folder/'sealed/apply_patch.py','formal_blind',item['method'],item['seed'])
            row['audited_scoring_pass']=True
        except (RuntimeError,ValueError,TimeoutError,subprocess.TimeoutExpired) as error:
            row['audited_scoring_pass']=False
            row['error']=str(error)
    write(out/'summary.json',{'benchmark':'ModelSpaceBench','method':'ModelSplice',
        'official_l3_original_fault':True,'official_S_plus_metric':True,'official_submission_or_budget':False,
        'same_unit_coordinate_domain_calibration_and_eval':True,'calibration_training_amplitudes':[.25,.75],
        'evaluation_amplitude':1.,'strong_holdout_generalization_claimed':False,
        'new_gradient_reference_claimed':False,'metrics':scores,'attempts':attempts})

def calibration(args):
    audit=read(args.audit)
    data=torch.load(args.calibration,map_location='cpu',weights_only=True)
    predicted=torch.as_tensor(audit['predictions'],dtype=torch.float64)
    error=float((predicted-data['targets']).square().sum())
    snap=audit['adapter_architecture']
    normal=snap['before']['retained_encoder_weight']==snap['after']['retained_encoder_weight']
    write(args.out,{'scope':'calibration_only','model_forward_calls':0,'identifiers':audit['identifiers'],
        'metrics':{'target_squared_error':error,'intact_encoder_weight_unchanged':normal}})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=('prepare','score','calibration'))
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--audit',type=Path)
    parser.add_argument('--calibration',type=Path)
    args=parser.parse_args()
    verify_slurm_limits()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if args.stage=='calibration':
        calibration(args)
    else:
        globals()[args.stage](args.out)
