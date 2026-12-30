"""Gross-error budgets needed to compensate the fixed child's lost positives."""
from source import HERE,load,check
from solver import Frontier,class_frontier
import json


def run():
    groups = load()
    saved = json.loads((HERE/'SUMMARY.json').read_bytes())['panels']
    output = {}
    for name,rows in groups.items():
        counts = saved[name]['totals']
        amount = counts['drop_correct']
        exact,robust = Frontier(rows),Frontier(rows,True)
        whole = class_frontier(rows)
        record = dict(lost_correct=amount,
                      all_child_correct_delta=counts['add_correct']-amount,
                      all_child_error_delta=counts['add_harm']-counts['drop_harm'])
        for mode,target in (('oracle',exact),('unknown_assignment',robust)):
            b = target.threshold(amount)
            check(b and target.at(b-1)<amount<=target.at(b),'threshold')
            record[mode] = dict(minimum_budget=b,one_less_gain=target.at(b-1),
                                first_sufficient_gain=target.at(b))
        bx,vg = next((b,v) for b,v in whole if v>=amount)
        below = max(v for b,v in whole if b<bx)
        check(below<amount<=vg,'class threshold')
        record['class_only'] = dict(minimum_budget=bx,one_less_gain=below,first_sufficient_gain=vg)
        output[name] = record
    return output


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
