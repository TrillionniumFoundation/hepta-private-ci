"""Actual retrospective-data CPU qualification; never a foundation-scale claim."""
from pathlib import Path
import argparse,json,torch
from train_stem_campaign import arguments,run,source_hashes
from config import HCSNConfig,CORE_PRESETS
from model import HCSNStem

def main():
    p=argparse.ArgumentParser();p.add_argument('--dataset',required=True);p.add_argument('--output',required=True)
    options=p.parse_args();root=Path(options.output);root.mkdir(parents=True,exist_ok=True)
    common=['--scale','0.1B','--dataset',options.dataset,'--batch-size','2','--eval-batch-size','4',
        '--column-block','8','--blocks-per-step','1','--fit-tokens','32','--dtype','float32','--device','cpu',
        '--seed','49878','--eval-every','4','--cpu-threads','1','--tiny-width','16','--tiny-layers','2']
    run(arguments(common+['--output',str(root/'resumed'),'--steps','4','--guard','--guard-episodes','2']))
    resumed=run(arguments(common+['--output',str(root/'resumed'),'--steps','8','--guard','--guard-episodes','2',
        '--resume',str(root/'resumed'/'last.pt'),'--test']))
    direct=run(arguments(common+['--output',str(root/'direct'),'--steps','8','--guard','--guard-episodes','2']))
    a=torch.load(root/'resumed'/'last.pt',map_location='cpu',weights_only=True)
    b=torch.load(root/'direct'/'last.pt',map_location='cpu',weights_only=True)
    assert a['model'].keys()==b['model'].keys()
    for name in a['model']: assert torch.equal(a['model'][name],b['model'][name]),name
    assert a['trainer']==b['trainer'] and a['presentations']==b['presentations']
    assert a['guard']['reference_metrics']==b['guard']['reference_metrics']
    assert a['guard']['reference_id']==b['guard']['reference_id']
    assert a['guard']['anchor_manifest']==b['guard']['anchor_manifest']
    arms={}
    for arm in ('head','body'):
        report=run(arguments(common+['--output',str(root/arm),'--steps','2','--arm',arm]))
        groups=report['net_parameter_changes']['groups']
        assert groups['input']['changed_elements']==0
        if arm=='head': assert groups['body']['changed_elements']==0 and groups['heads']['changed_elements']>0
        else: assert groups['heads']['changed_elements']==0 and groups['body']['changed_elements']>0
        arms[arm]=groups
    counts={}
    for size,(layers,width) in CORE_PRESETS.items():
        model=HCSNStem(HCSNConfig(width=width,layers=layers,input_dim=8,
            heads={n:{'dim':d,'kind':'mse'} for n,d in [('drive',4),('prediction',4),('value',1)]}),device='meta')
        counts[size]=sum(p.numel() for p in model.parameters())
    result=dict(status='passed',scope='CPU tiny runner qualification with real historical data; no target-scale training claim',
        dataset_sha256=a['contract']['dataset_sha256'],tiny_parameters=resumed['actual_parameters'],
        resume_4_plus_4_equals_direct_8_every_tensor=True,trainer_state_equal=True,sampler_presentations_equal=True,
        guard_fixed_reference_preserved=True,test_only_explicit_after_stop=len(a['test_history'])==1 and len(b['test_history'])==0,
        ablation_frozen_parameters=arms,target_scale_actual_meta_counts=counts,source_hashes=source_hashes(),
        resumed_checkpoint=resumed['checkpoint'],direct_checkpoint=direct['checkpoint'])
    (root/'runner_qualification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))

if __name__=='__main__':main()
