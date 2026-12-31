"""Restricted cardinality lower bounds. Include one independent required long slot."""
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r8_receipt as info
import r8_model as model
import r7_certify as replay
from r7_core import need
def run(known=None):
    rows=[x for x in info.source()['events']if x['status']=='candidate']
    fields,_=info.installed(info.source())
    case=model.Model()
    out=[]
    for i,row in enumerate(rows):
        W=fields[i]
        M,b=case.constraint(W,row['ppm'],0)
        up=len(row['short'])
        low=row['dual']['lower_bound']
        vals=list(range(low,up))if known is None else [q['k']for q in known[i]['trees']]
        U,v=replay.outer(M,b)
        signed=[]
        for j,k in enumerate(vals):
            need(k==low and k<up,'uncovered gap')
            if known is None:
                from r7_min import Search
                print('try',i,k,file=sys.stderr,flush=True)
                try:
                    result=Search(M,b,cap=7500).run(row['dual']['multipliers'],k)
                except RuntimeError as ex:
                    print('stopped',str(ex),file=sys.stderr,flush=True);break
                if 'proof'not in result:break
            else:result=known[i]['trees'][j]
            n=replay.replay(U,v,range(model.c.f.SIZE),k,result['proof'])
            need(n==result['n'],'size')
            signed.append(result);low+=1
        out.append(dict(initial=row['check']['before'],short_lower=low,short_upper=up,
                       all_lower=low+1,all_upper=up+1,trees=signed))
    if known is not None:need(out==known,'proof')
    return out
if __name__=='__main__':
    cases=json.loads((HERE/'r8_tree.json').read_bytes())
    print(json.dumps([{k:v for k,v in row.items()if k!='trees'}for row in run(cases)],indent=1))
