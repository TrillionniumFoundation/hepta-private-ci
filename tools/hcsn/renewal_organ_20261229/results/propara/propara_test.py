"""Training-only parser crosscheck and synthetic vote tests. No hidden labels."""
from collections import Counter
import itertools,json
from pathlib import Path
from propara_grid import projected,denominators,check
from propara_score import eval_arm,compare,event,norm,grid,MEASURES
from propara_recheck import rows,audit

def test(root):
    order=projected(root,"train")
    second=rows(root,"train",None)
    check(len(order)==len(second)==373,"training cardinality")
    for (i,r),(j,s,y) in zip(order,second):
        check(i==j and r==dict(s,states=y),"train source comparison")
    target=[r["states"] for i,r in order]
    attempts=[[[["","-","?","placeholder"][(i+t+j)%4] for t,_ in enumerate(seq)]
        for j,seq in enumerate(y)] for i,y in enumerate(target)]
    a,summary=eval_arm(order,attempts,target)
    stats,correct,ct,cf=audit(attempts,second)
    for k,v in summary["scores"].items():
        check((v["n"],v["correct"])==(stats[k],len(correct[k])),"metric mismatch")
    check(norm(" \tX  Y\n")=="x y","normalization")
    check(not grid(order[0][1],[]) and not grid(order[0][1], [[]]),"shape")
    check([event(*x) for x in [("-","?"),("?","-"),("a","?"),("?","?"),("a","b"),("","-")]]
       ==["create","destroy","resolution","same","move","abstain"],"event coding")
    toy=[(1,{"sentence_texts":["x","y"],"participants":["a","a"]})]
    ref=[[["-","?","x"],["x","x","y"]]]
    bad=[[["-","?"," X "],["x","x",""]]]
    ah,v=eval_arm(toy,bad,ref)
    check(v["scores"]["post"]["correct"]==3 and v["scores"]["raw_post"]["correct"]==2,"post typing")
    check(v["scores"]["trajectory"]["correct"]==1,"row identities")
    cases=0
    for d in itertools.product((-2,-1,0,1,2),repeat=4):
        A={"p":[[int(i<x) for i in range(2)] for x in d]}
        B={"p":[[int(i< -x) for i in range(2)] for x in d]}
        t=compare(dict.fromkeys(MEASURES,A["p"]),dict.fromkeys(MEASURES,B["p"]))["post"]
        hist=Counter(abs(sum(s*w for s,w in zip(signs,d)))
           for signs in itertools.product([-1,1],repeat=4))
        check(sum(v for k,v in hist.items() if k>=abs(sum(d)))/16==t["p_two_sided"],"signs")
        cases+=1
    return {"training_axes":denominators(order),"json_tsv_retained_training_exact":True,
            "synthetic_arms_checked_measures":len(summary["scores"]),"sign_tests":cases,
            "unknown_and_absent_are_distinct":True,"empty_output_rejected_for_credit":True}

if __name__=="__main__":
    import sys
    print(json.dumps(test(Path(sys.argv[1])),sort_keys=True))
