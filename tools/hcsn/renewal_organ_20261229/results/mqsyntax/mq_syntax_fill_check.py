"""Only score the retrospective wrapper on the same locked examples."""
from pathlib import Path
import sys,json
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
from mq_syntax_cf import locked,load,predict,sha,core
from mq_syntax_fill import choose
from collections import Counter

def main(base,wide,old,new,scripts):
    locked()
    a,d,u,E,_=load(base,wide,old,new,scripts)
    before,items=predict(a,d,u,E,wide,scripts,choose)
    result={}
    for name,rows in items.items():
        s=Counter()
        for i,text,z in rows:
            y=a[600+i]['orig']['new_triples'][-1][2]
            b=text['rank_cover'][0];x=text['fill'][0]
            core.check(b is None or b==x,'prior changed')
            s['n']+=1;s['kept']+=b is not None
            s['filled']+=b is None and x is not None
            s['id_correct']+=x==y
            s['new_wrong']+=b is None and x is not None and x!=y
        result[name]=dict(s)
    return dict(scores=result,before=before,code=sha((root/'mq_syntax_fill.py').read_bytes()))

if __name__=='__main__':
    print(json.dumps(main(*map(Path,sys.argv[1:])),separators=(',',':'),sort_keys=True))
