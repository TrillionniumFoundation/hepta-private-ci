"""Post-hoc structural diagnostics, independent of the 300-question score."""
from itertools import permutations
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from batch import assess,sha,freeze

def evaluate(w):
    rows=[]
    def add(f,q,y):rows.append((f,q,None if y is None else str(y)))
    for names in [("Ara","Bina","Cedric","Dale"),("Rin","Mona","Klaus","Wei")]:
        labels=[14,21,18,37]
        a,b,c,d=names
        terms=[f"{x} has {k} seals. " for x,k in zip(names,labels)]
        left=f"{a} gives 4 seals to {b}. "
        right=f"{c} gives 7 seals to {d}. "
        for order in permutations(range(4)):
            start="".join(terms[i] for i in order)
            for m in (left+right,right+left):
                add("permutation",start+m+f"How many seals does {b} have?",labels[1]+4)
        start="".join(terms[:3])
        earn=f"{c} gives 5 seals to {a}. "
        send=f"{a} gives 17 seals to {b}. "
        end=f"How many seals does {b} have?"
        add("overlap",start+earn+send+end,38)
        add("overlap",start+send+earn+end,None)
        add("overlap",start+earn+send+end,38)
    for k in range(3,13):
        terms=[f"{s} owns {i+3} tokens. " for i,s in enumerate(
                ["Art","Bea","Clio","Dex","Ewa","Fay","Gabe","Hua","Iris","Jona","Kali","Lora","Milo"])]
        add("width","".join(terms[:k])+"How many tokens are there in total?",sum(range(3,k+3)))
    add("width","".join(terms)+"How many tokens are there in total?",None)
    req=[q for _,q,_ in rows]
    info={}
    for mode in ("primary","previous","direct"):
        values,state=assess(w,req,mode=mode)
        info[mode]=dict(output=state["answer"],graphs=state["bindings"],width=state["slots"],
            cases={f:dict(total=sum(tag==f for tag,_,_ in rows),
                          correct=sum(tag==f and y==a for (tag,_,y),a in zip(rows,values)),
                          wrong=sum(tag==f and a is not None and y!=a for (tag,_,y),a in zip(rows,values)))
                   for f in ("permutation","overlap","width")})
    assert info["primary"]==info["direct"]
    return dict(n=len(rows),source=sha(freeze(rows)),runs=info)
if __name__=="__main__":
    print(json.dumps(evaluate(Path(sys.argv[1])),sort_keys=True,indent=1))
