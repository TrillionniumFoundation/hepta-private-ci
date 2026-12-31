"""Post-hoc exposed-data sanity baseline; outside the permitted weight budget."""
import argparse
import json
from pathlib import Path
import torch
import pocket_core as core

def main(args):
    path=Path(args.targets)
    raw=path.read_bytes()
    labels=torch.tensor([r['target_class'] for r in json.loads(raw)['targets']])
    counts=torch.bincount(labels[:16],minlength=7)
    probabilities=(counts.double()+1)/(16+7)
    logits=probabilities.log().repeat(32,1)
    value={'schema':'hepta.wsp.training-prior-sanity.v1',
        'target_input_sha256':core.sha(raw),'source_sha256':core.sha(Path(__file__).read_bytes()),
        'declared_after_viewing_historical_results':True,'independent_validation':False,
        'used_for_weight_candidate_selection':False,'within_same_weight_support_or_budget':False,
        'new_model_forward_calls':0,'train16_class_counts':counts.tolist(),
        'laplace_pseudocount':1,'predicted_class':int(counts.argmax()),
        'probabilities':probabilities.tolist(),
        'metrics':{name:core.metrics(logits[a:b],labels[a:b]) for name,a,b in
                   [('fit16',0,16),('selection8',16,24),('retrospective8',24,32),('all32',0,32)]}}
    core.save(args.output,value)
    print(json.dumps(value))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--targets',required=True);p.add_argument('--output',required=True)
    main(p.parse_args())
