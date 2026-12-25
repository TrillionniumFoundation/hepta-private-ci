"""Frozen, direct-edit comparators for the confirmatory small-MLP panel."""


import torch

from train_small_models import MLP32


CONFIG = {
    'schema': 'mnist-confirmatory-baselines-v1',
    'analytical': {
        'source_trace': 'astra_results/runs/novalidation__mlp32__7_1pct_no_bias__dataset_known/record.json',
        'source_action_indices': [5, 7, 8],
        'margin': 3.0,
        'ridge_factor': 1.0,
        'pinv_rtol': 1e-5,
        'precision': 'float32',
        'repair_only_abstain': 'candidate repair balanced accuracy must strictly improve and no originally correct repair example may become wrong',
        'validation_assisted_candidates': ['source', 'ridge', 'pinv'],
        'validation_selection': 'highest balanced validation accuracy among candidates with no per-class recall loss greater than 0.02, ties prefer source then ridge then pinv; accept only strictly positive gain',
        'validation_calls': 3,
    },
    'bias_outlier': {
        'median_mad_multiplier': 6.0,
        'mad_consistency_factor': 1.4826,
        'absolute_floor': 1.0,
        'zero_scale': 'absolute_floor',
        'tie_break': 'smallest class index',
        'correction': 'replace most extreme qualifying bias with median of other nine biases',
        'abstain': 'no bias deviation strictly above threshold',
    },
}


def clone(state):
    return {k:v.detach().clone() for k,v in state.items()}


@torch.inference_mode()
def candidates(state, x, y):
    """The historical residual construction and both executed closed-form solves."""
    torch.set_num_threads(2)
    model = MLP32().eval(); model.load_state_dict(state)
    H = model.features(x).float()
    logits = model(x).float()
    n = len(y); rows = torch.arange(n)
    other = logits.clone(); other[rows,y] = -float('inf')
    deficits = (other.max(1).values + CONFIG['analytical']['margin'] - logits[rows,y]).clamp_min(0)
    residual = torch.zeros_like(logits); residual[rows,y] = deficits
    gram = H.T @ H
    ridge = gram.trace() / H.shape[1] * CONFIG['analytical']['ridge_factor']
    eye = torch.eye(H.shape[1],dtype=H.dtype)
    delta_ridge = torch.linalg.solve(gram+ridge*eye,H.T@residual).T
    delta_pinv = (torch.linalg.pinv(H,rtol=CONFIG['analytical']['pinv_rtol'])@residual).T
    result = {}
    for name,delta in [('ridge',delta_ridge),('pinv',delta_pinv)]:
        candidate = clone(state)
        candidate['classifier.weight'] = state['classifier.weight']+delta.to(state['classifier.weight'].dtype)
        assert all(torch.equal(state[k],candidate[k]) for k in state if k.endswith('.bias'))
        result[name] = candidate
    return result, {'ridge':float(ridge),'deficit_by_class':[float(deficits[y==i].mean()) for i in range(10)],
                    'delta_norms':{'ridge':float(delta_ridge.norm()),'pinv':float(delta_pinv.norm())}}


@torch.inference_mode()
def repair_choice(state, x, y):
    options, calc = candidates(state,x,y)
    model = MLP32().eval(); model.load_state_dict(state); original_pred=model(x).argmax(1)
    model.load_state_dict(options['pinv']); candidate_pred=model(x).argmax(1)
    gain = float((candidate_pred==y).float().mean()-(original_pred==y).float().mean())
    lost = int(((original_pred==y)&(candidate_pred!=y)).sum())
    # Balanced repair set has exactly 20 images per class, so overall accuracy equals balanced accuracy.
    chosen = 'pinv' if gain>0 and lost==0 else 'source'
    return clone(options[chosen] if chosen!='source' else state), {'choice':chosen,'repair_accuracy_gain':gain,'originally_correct_lost':lost,**calc}


def validation_choice(state, x, y, e):
    options,calc=candidates(state,x,y)
    options={'source':clone(state),**options}
    source=e.metrics(state,'validation')
    metrics={name:e.metrics(value,'validation') for name,value in options.items()}
    selected='source';best=source['balanced_accuracy']
    for name in ('ridge','pinv'):
        current=metrics[name]
        retained=all(a-b <= 0.02 for a,b in zip(source['recall'],current['recall']))
        if retained and current['balanced_accuracy']>best:
            selected,best=name,current['balanced_accuracy']
    return clone(options[selected]), {'choice':selected,'candidate_validation':metrics,'validation_calls':3,**calc}


def bias_outlier(state):
    b=state['classifier.bias'].double()
    median=b.median().item()
    mad=(b-median).abs().median().item()
    threshold=max(CONFIG['bias_outlier']['absolute_floor'],6*1.4826*mad)
    distances=(b-median).abs().tolist()
    qualifying=[i for i,d in enumerate(distances) if d>threshold]
    if not qualifying:return clone(state),{'choice':'source','threshold':threshold,'median':median,'mad':mad}
    index=min(qualifying,key=lambda i:(-distances[i],i))
    peer=torch.cat((b[:index],b[index+1:]))
    reference=float(peer.median())
    candidate=clone(state)
    candidate['classifier.bias'][index]=reference
    return candidate,{'choice':'bias_outlier','index':index,'threshold':threshold,'median':median,
                      'mad':mad,'peer_reference':reference}


