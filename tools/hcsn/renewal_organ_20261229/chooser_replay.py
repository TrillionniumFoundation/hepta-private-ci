"""Independent CLI reproduction and exact expected costs for fully recoverable schedules."""
from pathlib import Path
from hashlib import sha256
from fractions import Fraction
import sys,subprocess,json
ROOT=Path(__file__).resolve().parent


def weighted(pairs):
    # With a common early flip or truthful responses the loss gap is independent
    # of the selected arm. Therefore this rational expectation is exactly computable.
    level=32
    total=0
    for cf,ct in pairs:
        total+=(64-level)*cf+level*ct
        level=max(0,min(64,level+cf-ct))
    return Fraction(total,64)


def main():
    receipts={}
    parsed={}
    for prefix in ('chooser_proof','chooser_score','context_score','alias_score'):
        raw=subprocess.check_output([sys.executable,'-I','-B',prefix+'.py'],cwd=ROOT,timeout=240)
        expected=(ROOT/(prefix+'.json')).read_bytes()
        if json.loads(raw)!=json.loads(expected):raise ArithmeticError('receipt '+prefix)
        receipts[prefix]=sha256(expected).hexdigest()
        parsed[prefix]=json.loads(expected)
    expected={}
    for key in ('local','far','blocks','early','fast','mixed'):
        row=parsed['chooser_score']['experiments'][key]
        cost=weighted(row['score_only_cost_pairs'])
        if cost!=row['primary']['weighted']:raise ArithmeticError('weighted path')
        expected[key]=str(cost)
    flags={}
    for key in ('honest','early'):
        record=parsed['alias_score'][key]
        c=sum(weighted(z['all_costs']) for z in record['phases'])
        ref=record['lower_bound_flags_only']
        flags[key]={'expectation':str(c),'mean_cost':float(c),'lower_bound':ref,'excess':float(c-ref)}
    return dict(sha256=receipts,alias_exact=flags,main_exact=expected,
                script=sha256(Path(__file__).read_bytes()).hexdigest(),service_actions=0)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
