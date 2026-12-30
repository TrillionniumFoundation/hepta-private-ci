"""Paired counterfactual on the disclosed screen grid. Do not dispatch previous proposals."""
from collections import Counter
import json
from pathlib import Path
import sys
from mobile_next_quantity_cases import cases,expected,table
from mobile_next_nlx_eval import desired_or_none,observed
from mobile_next_nlx_field import analytic
from mobile_next_runtime import check


def compare(result):
    check(not result['errors'],'incomplete run')
    stats=Counter()
    mismatches=Counter()
    for s,log in zip(cases(),result['actual'],strict=True):
        check(log['completed'],'missing case')
        rows=table(s)
        reference=expected(s)
        old=desired_or_none(*analytic(s['q'],observed(rows)),rows)
        new=(log['index'],log['value']) if log['dispatch'] else None
        stats['n']+=1
        stats['old_correct']+=int(old==reference)
        stats['old_omissions']+=int(old is None and reference is not None)
        stats['old_wrong_values']+=int(old is not None and reference is not None and old!=reference)
        stats['old_prohibited']+=int(old is not None and reference is None)
        stats['new_correct']+=int(new==reference)
        stats['newly_incorrect']+=int(old==reference and new!=reference)
        if old!=reference:
            mismatches[s['task']]+=1
    return dict(counts=stats,prior_misses_by_type=mismatches)


if __name__=='__main__':
    print(json.dumps(compare(json.loads(Path(sys.argv[1]).read_bytes())),sort_keys=True))
