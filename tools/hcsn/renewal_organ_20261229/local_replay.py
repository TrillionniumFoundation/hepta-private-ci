"""Re-run the four integer experiments in isolated processes and compare published aggregates."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction
import json,sys,subprocess
ROOT=Path(__file__).resolve().parent


def main():
    identities={}
    for name in ('local_proof','local_chain','local_eval','local_parents'):
        expected=(ROOT/(name+'.json')).read_bytes()
        raw=subprocess.check_output([sys.executable,'-I','-B',name+'.py'],cwd=ROOT,timeout=360)
        if json.loads(expected)!=json.loads(raw):raise ArithmeticError('receipt mismatch '+name)
        identities[name]=sha256(expected).hexdigest()
    experiments=json.loads((ROOT/'local_eval.json').read_bytes())['experiments']
    cross={}
    for lies in [0,1]:
        entry=experiments['guard'+str(lies)]
        a=Fraction(entry['local']['honest']['calls'],22)
        b=Fraction(entry['other']['honest']['calls'],5018)
        c=Fraction(sum(q['honest']['calls'] for q in experiments['fresh'+str(lies)].values()),5040)
        threshold=(b-c)/(b-a)
        cross[lies]=dict(local=str(a),nonlocal_mean=str(b),fresh=str(c),threshold=str(threshold),
                        threshold_float=float(threshold),saving_on_local=float(1-a/c))
    return dict(files=identities,break_even_if_parent_uniform_and_feedback_truthful=cross)


if __name__=='__main__':
    print(json.dumps(main(),sort_keys=True,indent=1))
