"""Finite support bound for joint edits with grammar and solver set fixed. No label access."""
from pathlib import Path
import sys,json
from collections import Counter
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from fixed import lock,fields,paths,verified,sha,display,need,pack
from quantity_chain.scope import resolve
from quantity_chain.binding import normal,locate,parse
from quantity_chain.page import Reject
from quantity_symbolic.field import Bank
from ceiling import candidates

def reachable(text):
    try:
        s=normal(text)
        pos=locate(s)
        return bool(pos and parse(s,pos))
    except Reject as reason:
        if str(reason)!="unconsumed_or_ambiguous":return False
    try:return bool(resolve(text)[3])
    except (ValueError,ArithmeticError,TypeError,KeyError,IndexError,RecursionError):return False

def bounds(w,panel,seal):
    folder,area=paths(w)
    p=json.loads(verified(folder/"panel.json",panel))
    d=json.loads(verified(area/"first/SEALED.json",seal))
    need(p["plan"]==d["plan"]==lock(w))
    texts=json.loads(verified(area/"heldout.json",p["questions"]))
    links=json.loads(verified(folder/"mapping.json",p["mapping"]))
    sym,_,_=fields(w)
    parent=json.loads(verified(area/"first/symbolic.json",d["runs"]["symbolic"]["digest"]))
    actual=json.loads(verified(area/"first/complete.json",d["runs"]["complete"]["digest"]))
    result={"all":Counter(),"numeric":Counter()}
    for text,row,z,y in zip(texts,links,parent,actual,strict=True):
        open_path=reachable(text)
        # Deliberately over-approximate. Even illegal dispatch to an unrelated existing
        # operator cannot create a new value if the entire set is empty.
        output=({z} if z is not None else candidates(text,Bank(sym))) or set()
        need(y is None or y in output or open_path)
        for name in (["all","numeric"] if row["numeric"] else ["all"]):
            c=result[name]
            c["arbitrary_action_possible"]+=int(open_path)
            c["earlier_or_bridge"]+=int(bool(output))
            c["bound"]+=int(open_path or bool(output))
            c["actual"]+=int(y is not None)
            c["hit_one_value_ceiling"]+=int(y is not None and not open_path and output=={y})
            c["same_input_new_value_possible"]+=int(open_path or bool(output-{y}))
    return dict(heldout=seal,post_prediction_diagnostic=True,labels_read=False,changed_any_weights=False,
                whole_source=p["total"],numeric_source=p["options_numeric"],attainable=result)

if __name__=="__main__":
    _,w,panel,seal=sys.argv
    sys.stdout.buffer.write(display(bounds(Path(w).resolve(),panel,seal)))
