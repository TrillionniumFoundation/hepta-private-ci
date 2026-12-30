"""Compact main counts for the final-vs-baseline comparison and frozen gates.
Regenerate the large, repetitive all-generation JSON with fold_scores.py."""
from pathlib import Path
import sys,os,json,hashlib

def digest(raw):
    z=json.loads(raw)
    keys=['all','vanilla','ntm','ntm/old','ntm/outside_old']
    keys.extend(f'{h}-hop/{s}'for s in ('ntm','vanilla')for h in (1,2,3))
    keys.extend(f'fold{j}/ntm'for j in range(5))
    keys.extend(f'fold{j}/{h}-hop/ntm'for j in range(5)for h in (1,2,3))
    hashes=z['seals']['sha']
    for a,b in [('pulse','fine'),('g1','g4'),('g2','g4'),('g3','g4')]:
        if hashes[a]!=hashes[b]or z['summary'][a]!=z['summary'][b]:
            raise ValueError('not the same frozen comparison')
    schema=['n','before','after','before_macro_f1','after_macro_f1','before_empty','after_empty',
            'before_nonempty_wrong','after_nonempty_wrong','new_correct','lost_correct','changed_sets']
    summary={}
    for k in keys:
        u=z['summary']['pulse'][k]
        v=z['summary']['g4'][k]
        d=z['changes']['pulse_to_g4'][k]
        summary[k]=[u['n'],u['exact_set'],v['exact_set'],u['macro_f1'],v['macro_f1'],u['empty'],
                    v['empty'],u['nonempty_wrong'],v['nonempty_wrong'],d['gains'],d['losses'],d['changed_set']]
    return dict(full_score_sha256=hashlib.sha256(raw).hexdigest(),schema=schema,groups=summary,
                gates=z['pooled'],hash_checks=z['commits'],all_fold_totals_not_lower=z['all_fold_totals_not_lower'],
                all_folds_loss_free=z['all_folds_loss_free'],all_fold_hops_not_lower=z['all_fold_hops_not_lower'],
                identity=[['pulse','fine'],['g1','g2','g3','g4']])
if __name__=='__main__':
    os.umask(0o077)
    print(json.dumps(digest(Path(sys.argv[1]).read_bytes()),indent=2,sort_keys=True))
