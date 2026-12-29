"""Evaluate a fixed sequence of 60 CLINC domain-routing edits after scoring ends.

Usage: python score_sequence.py prepared menu.json predictions.npy > retention.json
Inputs: a 60 x 5500 matrix of integer decisions (0 to 4) in corpus row order.
Also accepts a 61st row if the first row is the unedited parent. Optional .npz
key is 'predictions'. JSON integer arrays work as well. No model calls.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np


def intake(root, name, manifest):
    data = (root/name).read_bytes()
    if sha256(data).hexdigest() != manifest["outputs_sha256"][name]:
        raise ValueError("inconsistent evaluation material")
    return np.asarray(json.loads(data))


def records(path):
    if path.suffix == '.npy':
        return np.load(path,allow_pickle=False)
    if path.suffix == '.npz':
        with np.load(path,allow_pickle=False) as z:
            return z['predictions']
    return np.asarray(json.loads(path.read_bytes()))


def rate(mask, condition):
    n = int(mask.sum())
    k = int((mask & condition).sum())
    return {'hits':k,'n':n,'rate':k/n if n else None}


def evaluate(predictions, menu, intents, gold, source):
    p = np.asarray(predictions)
    if (p.shape not in ((60,5500),(61,5500)) or p.dtype.kind not in 'iu'
            or p.min()<0 or p.max()>4):
        raise ValueError("expected 60 or 61 x 5500 integer decisions in 0..4")
    if any(x.shape != (5500,) for x in (gold,intents,source)):
        raise ValueError("wrong label dimensions")
    sequence = [(j, menu[str(j)]['intents'][i]) for i in range(15) for j in range(1,5)]
    if len(set(k for _,k in sequence))!=60:
        raise ValueError("menu collision")
    born = np.zeros(len(gold),dtype=int)
    for step,(label,name) in enumerate(sequence,1):
        group = intents==name
        if group.sum()!=30 or not (gold[group]==label).all():
            raise ValueError("inconsistent domain mapping")
        born[group] = step
    known = born>0
    reject = ~known
    if (not np.array_equal(known,source=='known') or not np.array_equal(reject,gold==0)
            or (source=='other').sum()!=2700 or (source=='oos').sum()!=1000):
        raise ValueError("incorrect unknown groups")
    baseline = len(p)==61
    previous = p[0] if baseline else None
    admitted_correct = np.zeros(len(gold),bool)
    still_correct = np.zeros(len(gold),bool)
    traces = []
    for i,current in enumerate(p[-60:],1):
        new = born==i
        old = known & (born<i)
        active = old | new
        ok = current==gold
        was_ok = previous==gold if previous is not None else np.zeros(len(gold),bool)
        # Once an initially correct response is lost, never count it as uninterrupted.
        still_correct[old] &= ok[old]
        admitted_correct[new] = ok[new]
        still_correct[new] = ok[new]
        row = dict(step=i, domain=sequence[i-1][0], intent=sequence[i-1][1],
                   new_accuracy=rate(new,ok), installed_accuracy=rate(active,ok),
                   old_accuracy=rate(old,ok),
                   retained_from_previous=rate(old & was_ok,ok),
                   retained_from_installation=rate(old & admitted_correct,ok),
                   never_lost_since_installation=rate(old & admitted_correct,still_correct),
                   old_output_identical=rate(old, current==previous) if previous is not None
                   else rate(old,ok),
                   old_wrong_repaired=rate(old & ~was_ok,ok),
                   permanent_unknown_false_accept=rate(reject,current!=0),
                   original_oos_false_accept=rate(source=='oos',current!=0),
                   unused_domain_false_accept=rate(source=='other',current!=0))
        if previous is not None:
            row["new_before_edit"]=rate(new,was_ok)
            row["permanent_unknown_lost_rejection"]=rate(reject & was_ok, current!=0)
        traces.append(row)
        previous = current
    last = p[-1]==gold
    # Each installation cohort contributes once to the final summary. The final
    # cohort had no subsequent edit, so it is excluded from exposure-based rates.
    prior = known & (born<60)
    return dict(definition="Correct means predicted domain equals the official intent's mapped domain. "
                           "Retention is measured on examples, not exact 150-way intent classification.",
                parent_supplied=baseline,steps=traces,
                final=dict(installed_accuracy=rate(known,last),
                           correct_at_installation=rate(known,admitted_correct),
                           exposed_correct_at_installation=rate(prior,admitted_correct),
                           retained_after_later_edits=rate(prior & admitted_correct,last),
                           uninterrupted_after_later_edits=rate(prior & admitted_correct,still_correct),
                           recovered_after_loss=rate(prior & admitted_correct & ~still_correct,last),
                           permanent_unknown_rejection=rate(reject,last)),
                per_cohort=[dict(step=t, domain=label, intent=name, subsequent_edits=60-t,
                                  install_accuracy=rate(born==t,admitted_correct),
                                  final_accuracy=rate(born==t,last),
                                  final_given_correct_initial=rate((born==t)&admitted_correct,last)
                                  if t<60 else None)
                            for t,(label,name) in enumerate(sequence,1)])


def main(root, menu, predictions):
    manifest = json.loads((root/'manifest.json').read_bytes())
    report = evaluate(records(predictions),json.loads(menu.read_bytes()),
                      *(intake(root,f,manifest) for f in ('intents.json','gold.json','source.json')))
    report['source'] = {key:sha256(p.read_bytes()).hexdigest() for key,p in (
        ('menu',menu),('predictions',predictions),('manifest',root/'manifest.json'),
        ('script',Path(__file__)))}
    print(json.dumps(report,indent=2,allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
