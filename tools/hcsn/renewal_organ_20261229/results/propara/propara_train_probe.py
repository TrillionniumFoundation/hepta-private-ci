"""Second-only training checks for temporal cues and source constraints.
The no-label controls see only participant strings and sentences.
"""
import os,re,json,argparse
from collections import Counter,defaultdict
from pathlib import Path
from propara_grid import check,projected,jsonb,write
from propara_score import norm,eval_arm
from propara_recheck import rows,audit
from propara_train_audit import canonical_aliases,lexical_match

def control(sentence_texts,participants,variant):
    # Read only the currently visible sentence except for lead, explicitly
    # a noncausal, one-step offset sensitivity control.
    texts=list(map(norm,sentence_texts))
    out=[]
    for j,name in enumerate(participants):
        n=participants[(j+1)%len(participants)] if variant=="rotated" else name
        aliases=canonical_aliases(n)
        seq=["-"]
        for ix in range(len(texts)):
            current=ix+1 if variant=="lead" else ix-1 if variant=="lag" else ix
            mentioned=0<=current<len(texts) and any(lexical_match(texts[current],s)for s in aliases)
            if variant=="pulse":
                seq.append("?" if mentioned else "-")
            else:
                seq.append("?" if mentioned or seq[-1]=="?" else "-")
        out.append(seq)
    return out

def state_inventory(order):
    # This is a reference-only availability check, never a prediction.
    z=Counter()
    for i,row in order:
        current=row["sentence_texts"]
        lower=list(map(norm,current))
        parts=row["participants"]
        z["raw_name_excess"]+=len(parts)-len(set(parts))
        z["raw_text_duplicate_sentences"]+=len(current)-len(set(current))
        for j,n in enumerate(parts):
            for k in range(j+1,len(parts)):
                if n==parts[k]:
                    z["same_raw_identity_pairs"]+=1
                    a,b=row["states"][j],row["states"][k]
                    z["same_raw_identity_label_conflict_post"]+=sum(norm(x)!=norm(y) for x,y in zip(a[1:],b[1:]))
                    z["same_raw_identity_conflicting_trajectory"]+=int(a!=b)
                    z["same_raw_identity_label_conflict_terminal"]+=int(norm(a[-1])!=norm(b[-1]))
        for seq in row["states"]:
            z["always_stable_trajectory"]+=int(len(set(map(norm,seq)))==1)
            z["stable_post"]+=int(len(set(map(norm,seq[1:])))==1)
            for t,v in enumerate(seq):
                if not t:
                    continue
                y=norm(v)
                if y in ("-","?"):
                    z["free_tags"]+=1
                    continue
                z["named"]+=1
                for k,strings in (("current",current[t-1:t]),("prefix",current[:t]),("full",current)):
                    target=norm(v)
                    z[k+"_raw"]+=int(any(s.find(v)!=-1 for s in strings))
                    z[k+"_norm"]+=int(any(norm(s).find(target)!=-1 for s in strings))
                    # Independent bounded span inventory by direct Unicode
                    # edge checks, without regular expression lookaround.
                    bounded=False
                    for s in strings:
                        text=norm(s)
                        a=text.find(y)
                        while a!=-1:
                            b=a+len(y)
                            if (a==0 or not (text[a-1].isalnum() or text[a-1]=="_")) and (
                                b==len(text) or not (text[b].isalnum() or text[b]=="_")):
                                bounded=True
                                break
                            a=text.find(y,a+1)
                        if bounded:
                            break
                    z[k+"_word"]+=int(bounded)
    return dict(z)

def measure(base,primary):
    first=json.loads(primary.read_bytes())
    order=projected(base,"train")
    second=rows(base,"train",None)
    inv=state_inventory(order)
    for k,v in (("current","current"),("prefix","prefix_single"),("full","paragraph_single")):
        for t,target in (("norm","substring"),("word","wordbounded")):
            check(inv[k+"_"+t]==first["copy_upper"]["available"][v+"_"+target]["post"],"source ceiling")
    summary={}
    for a in ("persist","pulse","lag","lead","rotated"):
        p=[control(x["sentence_texts"],x["participants"],a)for i,x in order]
        _,s=eval_arm(order,p,[x["states"] for i,x in order])
        c,g,_,_=audit(p,second)
        for k,stats in s["scores"].items():
            check((c[k],len(g[k]))==(stats["n"],stats["correct"]),"second source")
        summary[a]={"correct":{k:v["correct"] for k,v in s["scores"].items()},
                    "existence_macro_f1":s["existence"]["macro_f1_fixed_classes"]}
    return {"scope":"training only","independent_copy_inventory":inv,"label_free_mentions":summary}

if __name__=="__main__":
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ["base","primary","out"]:a.add_argument(n,type=Path)
    args=a.parse_args()
    print(write(args.out,jsonb(measure(args.base,args.primary))))
