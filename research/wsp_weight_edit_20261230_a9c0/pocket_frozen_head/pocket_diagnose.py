"""Post-selection diagnostics on exposed rows; no new edit or encoder call."""
import argparse
import json
from pathlib import Path
import numpy as np
import torch
import pocket_core as core
import pocket_optimizers as opt

def main(args):
    torch.set_num_threads(1)
    data,pins=core.read_inputs(args.capture,args.binding,args.parent,args.child)
    fit=Path(args.fit)
    frozen_raw=(fit/'SELECTIONS.frozen.private.json').read_bytes()
    frozen=json.loads(frozen_raw)
    raw_result=(fit/'RESULT.private.json').read_bytes()
    if core.sha(raw_result)!=frozen['fit_result_sha256']:raise ValueError('fit changed')
    protocol_raw=(fit/'PROTOCOL.private.json').read_bytes()
    protocol=json.loads(protocol_raw);fit_result=json.loads(raw_result)
    if (core.sha(protocol_raw)!=frozen['protocol_sha256'] or
            fit_result['protocol_sha256']!=frozen['protocol_sha256'] or
            frozen['selections']!=fit_result['selections']):
        raise ValueError('diagnostic frozen fit/protocol binding differs')
    core.verify_pins(protocol['input_pins']);core.verify_pins(protocol['source_pins'])
    if pins!=protocol['input_pins']:
        raise ValueError('diagnostic inputs differ from the frozen fit source')
    source_pins={str(Path(__file__).resolve()):core.sha(Path(__file__).read_bytes())}
    output=Path(args.output);output.mkdir(parents=True,exist_ok=False)
    core.save(output/'PROTOCOL.private.json',{'schema':'wsp.pocket-diagnostic.v1',
        'role':'post-selection historical diagnosis','source_sha256':core.sha(Path(__file__).read_bytes()),
        'source_pins':source_pins,'fit_source_pins':protocol['source_pins'],
        'fit_protocol_sha256':core.sha(protocol_raw),'fit_result_sha256':core.sha(raw_result),
        'frozen_selection_sha256':core.sha(frozen_raw),'input_pins':pins,'new_fit':False,
        'same_source_as_frozen_fit':True})
    h=core.forward_hidden(data,data['parent'],list(range(32))).double()
    s=core.forward_tail(data,data['parent'],h.float()).double()
    x=h[:16]-h[:16].mean(1,keepdim=True)
    across=x.mean(0,keepdim=True);residual=x-across
    permutation=torch.randperm(16,generator=torch.Generator().manual_seed(2026123031))
    zero=torch.zeros(768,dtype=torch.float64)
    actual=opt.gradient(x,s[:16],data['labels'][:16],zero,False)
    shuffled=opt.gradient(x,s[:16],data['labels'][:16][permutation],zero,False)
    directions={}
    for family,choice in frozen['selections'].items():
        if choice is None:continue
        raw=(fit/choice['A_file']).read_bytes()
        if core.sha(raw)!=choice['A_sha256']:raise ValueError('candidate changed')
        a=torch.from_numpy(np.frombuffer(raw,dtype='<f4').copy().reshape(1,768))
        candidate={k:v.clone() for k,v in data['parent'].items()};candidate[core.KEY_A]=a
        directions[family]=(core.effective(data,candidate).double()-core.effective(data,data['parent']).double()).reshape(-1)
    def cosine(a,b):
        if a is None or b is None:return None
        denominator=float(torch.linalg.vector_norm(a)*torch.linalg.vector_norm(b))
        return float(torch.dot(a,b)/denominator) if denominator else None
    def relative_norm(a,b):
        denominator=float(torch.linalg.vector_norm(b))
        return float(torch.linalg.vector_norm(a)/denominator) if denominator else None
    radius=json.loads(raw_result)['radius']
    wrong=[]
    for i in range(32):
        label,top=int(data['labels'][i]),int(s[i].argmax())
        if label==top:continue
        margin=float(s[i,top]-s[i,label])
        contrast=float(torch.linalg.vector_norm(h[i,label]-h[i,top]))
        wrong.append({'index':i,'margin':margin,'contrast_norm':contrast,
                      'required_norm_real_affine':margin/contrast if contrast else None,
                      'margin_minus_max_ideal_change':margin-radius*contrast,
                      'excluded_real_affine_only':margin>radius*contrast})
    result={'schema':'wsp.pocket-diagnostic-result.v1','new_fit':False,'new_encoder_calls':0,
        'train_centered_feature_within_row_state_fraction':relative_norm(residual,x),
        'true_vs_permuted_ce_gradient_relative_difference':relative_norm(actual-shuffled,actual),
        'true_vs_permuted_ce_gradient_cosine':cosine(actual,shuffled),
        'direct_vs_permuted_effective_delta_cosine':cosine(directions.get('direct'),directions.get('permuted_labels')),
        'direct_vs_CE_PGD_effective_delta_cosine':cosine(directions.get('direct'),directions.get('CE_PGD')),
        'selected_directions_available':sorted(directions),
        'parent_argmax_counts':torch.bincount(s.argmax(-1),minlength=7).tolist(),
        'labels_counts':torch.bincount(data['labels'],minlength=7).tolist(),
        'radius':radius,'wrong_rows':wrong,'excluded_wrong_rows_real_affine_only':sum(r['excluded_real_affine_only'] for r in wrong),
        'not_a_full_F32_or_two_layer_bound':True,'does_not_prove_all_encoder_features_uninformative':True}
    result['unavailable_comparisons']=[name for name,value in result.items() if value is None]
    core.verify_pins(pins);core.verify_pins(protocol['source_pins']);core.verify_pins(source_pins)
    core.save(output/'RESULT.private.json',result)
    print(json.dumps({k:v for k,v in result.items() if k!='wrong_rows'}))

if __name__=='__main__':
    parser=core.input_arguments(argparse.ArgumentParser());parser.add_argument('--fit',required=True)
    main(parser.parse_args())
