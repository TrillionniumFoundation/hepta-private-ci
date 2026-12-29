"""Score locked predictions and publish statistics without any original queries."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from .fields import compile_field, decide, digest, project
from .score_clinc import scores
from .score_sequence import evaluate, intake


SIZES = ['0.1B','0.5B','1B']


def pair(a,b,gold,intents,source):
    """Descriptive sensitivity to intent composition. Keep the OOS mix fixed."""
    win, lose = a==gold, b==gold
    delta = win.astype(float)-lose
    exact = np.mean([delta[gold==k].mean() for k in range(5)])
    generator = np.random.default_rng(456432)
    def resample(group):
        x = np.array([delta[intents==i].mean() for i in np.unique(intents[group])])
        return generator.choice(x, (10000,len(x)), replace=True).mean(axis=1)
    test = sum(resample(gold==k) for k in range(1,5))
    test += (27*resample(source=='other')+10*delta[source=='oos'].mean())/37
    return {'different':int(np.sum(a!=b)), 'a_wins':int(np.sum(win & ~lose)),
            'a_losses':int(np.sum(lose & ~win)), 'macro_delta':float(exact),
            'intent_resample_fixed_oos_025_975':np.quantile(test/5,[.025,.975]).tolist()}


def assess(root,menu,output):
    manifest = json.loads((root/'manifest.json').read_bytes())
    inputs = intake(root,'requests.json',manifest)
    intents,gold,source = (intake(root,k+'.json',manifest) for k in ('intents','gold','source'))
    if len(inputs)!=5500 or len(np.unique(inputs))!=5500:
        raise ValueError("unexpected test version")
    m = json.loads(menu.read_bytes())
    preds, meta = {}, {}
    voc, writes = compile_field()
    with np.load(output/'lexicon.npz',allow_pickle=False) as z:
        np.testing.assert_array_equal(z['edits'],writes)
        np.testing.assert_array_equal(z['vocab'],voc)
    table = json.loads((output/'table.json').read_bytes())
    if digest(writes)!=table['coefficient_history'] or digest(writes.sum(axis=0))!=table['final']:
        raise ValueError("inconsistent table")
    with np.load(output/'controls.npz',allow_pickle=False) as z:
        preds.update({k:z[k] for k in z.files})
    for size in SIZES:
        data = json.loads((output/(size+'.json')).read_bytes())
        with np.load(output/(size+'.npz'),allow_pickle=False) as z:
            if (digest(z['scores'])!=data['score_hash'] or digest(project(size))!=data['readout']
                    or digest(z['readout'])!=data['readout'] or data['size']!=size):
                raise ValueError("inconsistent readout")
            p = z['predictions']
            np.testing.assert_array_equal(decide(z['scores'])[z['indices']],p)
            preds[size] = p
            preds[size+'_PRED'] = z['parent_head']
            preds[size+'_reset'] = z['reset']
            meta[size] = data
    cards,retention,comparisons = {},{},{}
    for name,p in preds.items():
        if p.shape!=(61,5500) or p.dtype.kind not in 'iu' or p.min()<0 or p.max()>4:
            raise ValueError(name)
        card = scores(root,p[-1].tolist())
        card['all_decisions_sha256_int8'] = sha256(p.astype(np.int8).tobytes()).hexdigest()
        card['different_vs_1b_all_steps'] = int(np.sum(p!=preds['1B']))
        card['accepted'] = int(np.sum(p[-1]!=0))
        card['correct_given_accepted'] = (
            float((p[-1][p[-1]!=0]==gold[p[-1]!=0]).mean()) if card['accepted'] else None)
        cards[name] = card
        retention[name] = evaluate(p,m,intents,gold,source)['final']
        comparisons['1B_minus_'+name] = pair(preds['1B'][-1],p[-1],gold,intents,source)
    detail = evaluate(preds['1B'],m,intents,gold,source)
    first = scores(root,preds['1B'][0].tolist())
    steps = []
    for step in detail['steps']:
        steps.append([step['step'],step['intent'],step['new_before_edit']['hits'],
                      step['new_accuracy']['hits'],step['old_accuracy']['hits'],
                      step['retained_from_previous']['n']-step['retained_from_previous']['hits'],
                      step['old_wrong_repaired']['hits'],step['permanent_unknown_false_accept']['hits']])
    return dict(freeze='6db4b2ff4202a78b87b4d40409c0e9dd2633bce3',data=manifest,
                field=table, dense=meta, final=cards, initial_1B=first, retention=retention,
                pairs=comparisons,
                steps_1B_columns=['step','intent','new_correct_pre','new_correct_post',
                                  'old_correct','old_correct_to_wrong','old_wrong_to_correct',
                                  'unknown_false_accept'],
                steps_1B=steps)


if __name__ == '__main__':
    print(json.dumps(assess(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
