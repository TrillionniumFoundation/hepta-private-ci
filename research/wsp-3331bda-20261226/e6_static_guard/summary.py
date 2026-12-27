"""Display signed gains. Positive indicates improvement for each reported quantity."""
from pathlib import Path
from fractions import Fraction as F
import json

def load(key):
    return json.loads((Path(__file__).parent/key).read_text())

def main():
    s=load('scores.json')
    print(s['software'])
    print(load('timing.json'))
    print(load('build_cost.json'))
    for label,domain in s['domains'].items():
        print(label,load('choices_'+label+'.json')['counts'])
        print('guard lower',[(k,float(F(v))) for k,v in domain['lower'].items()])
        for name,report in domain['scores'].items():
            print(label,name,report['finite']['population'],report['against_greedy'])
            for k,r in report['arms'].items():
                g=r['gain'] if k!='base' else r['total']
                print(k,*(round(x,9) for x in (g['mean'],-g['CVaR95'],-g['calls'],g['J'])),
                        r['losses'],r['wins'])
if __name__=='__main__':
    main()
