"""After-lock law shifts with no edits. Shifted laws are diagnostic, never a release gate."""
from pathlib import Path
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from r9_recover import f,c,a,j,record,need,sha,edge,original
LOCK='50ad870d5bcbbf952d8c4f3cfa2b112a3c78eb950d49323e850c7aebacce52c4'
TEST=(('near_static',64,12,0,()),('strong_static',64,16,0,()),
      ('weak_markov',64,13,1,()),('clean_markov',64,18,1,()),
      ('independent',64,16,4,()),('alternating',64,16,6,()),
      ('terminal',64,16,0,(63,)),('pulse',64,16,0,(50,54,57,61)),
      ('middle',96,15,0,(48,)),('mid_reverse',96,16,0,(78,)),
      ('mid_stationary',96,13,0,()),('mid_markov',96,16,1,()),
      ('deeper',128,14,0,()),('long_rapid',128,16,2,()),
      ('late_pulse',128,17,0,(63,102,110)),('penultimate',128,16,0,(104,)))
def source():
    raw=(HERE/'r9_recover.json').read_bytes()
    need(sha(raw)==LOCK,'fixed R9 field')
    return json.loads(raw)
def main():
    picks=source()['picks']
    _,o,v=c.p.cases()[0]
    blocks=a.parts(o,v,16)
    out=[]
    for law in TEST:
        D,A,B,C,_=j.refine(law,blocks,picks[f.NAMES.index(law[1])])
        data=[record(z,law,0)for z in (original(D,C),edge(D,A,C),edge(D,B,C))]
        out.append(dict(law=law,vs_original=data[0],vs_r6=data[1],vs_r8=data[2]))
        print(law[0],*(z['net'][0]for z in data),data[2]['perturbed']['net_lower'],file=sys.stderr,flush=True)
    return dict(recovery=LOCK,results=out)
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
