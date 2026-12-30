"""Post-seal 42-arm evaluation driver. Python 3.10+.
An external, authorized release spec binds the seal and the ordered contrasts.
Never calls a prediction program. All common scoring functions are unmodified.
"""
import os,json,argparse,re
from pathlib import Path
from collections import defaultdict
from propara_grid import check,sha,write,jsonb,denominators
from propara_score import validate,score,distinct,references,norm
from propara_recheck import second
from propara_attribution import diagnostic,spec
from propara_prior_cross import run as previous

FORECAST='b57b09b89caf91262af85965eca045bf2c82ea4d'
PROGRAM='792dc9bf41777d5c8efddeb18e0a6383131359052f17481b21edc271546beb66'
INPUT='647b897f45b1814634a9e2c85142d76b65c0f29a078f73b48b5a4bad0a88020d'
TRAIN='4abd2bc218ff1486b77652088b7ae5142ce15ef94c222a1ecb9cf861f9d7334c'
ORDER='5616151adf0b0e99ee9c6094c565e8e8d06f0b2fa4f03e7357d3e4697955a782'
DIMS=dict(paragraphs=50,sentences=339,participants=214,post_sentence_cells=1483,including_initial=1697)
def roster(arms,pairs,triples):
    check(type(pairs)==list and type(triples)==list,"ordered comparisons")
    check((len(arms),len(pairs),len(triples))==(42,66,7),"stage cardinality")
    spec(arms,pairs,triples)

def partition(primary,attribution,summary,pred,truth):
    from itertools import chain
    def flatten(raw):return list(map(norm,chain.from_iterable(track[1:]for row in raw for track in row)))
    ref=flatten(truth)
    flat={k:flatten(v)for k,v in pred.items()}
    whole=attribution["groups"]["all"]
    data={}
    for triple,values in whole["triples"].items():
        g,c,b=triple.split("/")
        x=dict(zip(attribution["columns"]["triples"],values))
        head=lambda key:primary["arms"][key]["scores"]["post"]["correct"]
        q=dict.fromkeys(('followed_proposal','kept_base','same_all','changed_outside_proposal','different_third',
                         'all_guard_gain','all_guard_loss','outside_gain','outside_loss','proposal_third_gain','proposal_third_loss'),0)
        for a,p,o,r in zip(flat[g],flat[c],flat[b],ref,strict=True):
            label=('same_all' if a==p else 'changed_outside_proposal') if p==o else (
                'kept_base' if a==o else 'followed_proposal' if a==p else 'different_third')
            q[label]+=1
            if (a==r)!=(o==r):
                gain='gain' if a==r else 'loss'
                q['all_guard_'+gain]+=1
                if p==o:q['outside_'+gain]+=1
            if label=='different_third' and (p==r)!=(o==r):
                q['proposal_third_'+('gain' if p==r else 'loss')]+=1
        check(all(x[k]==v for k,v in q.items()if k in x),"three-way partition")
        for event in ('gain','loss'):
            check(q['all_guard_'+event]==x['accepted_'+event]+x['residual_'+event]+q['outside_'+event],"protected accounting")
            check(x['proposal_'+event]==x['accepted_'+event]+q['proposal_third_'+event]+x['missed_gain' if event=='gain' else 'avoided_loss'],"proposal accounting")
        x.update(q)
        check(head(g)-head(b)==q['all_guard_gain']-q['all_guard_loss'],"guard delta")
        check(head(c)-head(b)==x["proposal_gain"]-x["proposal_loss"],"proposal delta")
        data[triple]=dict(net_guard=head(g)-head(b),net_proposal=head(c)-head(b),**x)
    eq=defaultdict(list)
    for k,h in primary['outputs'].items():eq[h].append(k)
    return dict(verified=True,triples=data,identical_files=[sorted(v)for v in eq.values()if len(v)>1],
                earlier=summary['groups'].get('prior',{}).get('n',0),
                prior_cross=summary['groups'].get('prior_cross',{}).get('n',0),
                paragraph_counts=attribution['same_name_constraints'])

def execute(train,root,private,evidence,release,out):
    os.umask(0o077)
    check(not out.exists(),"fresh report directory")
    plan=json.loads(release.read_bytes(),object_pairs_hook=distinct)
    check(plan["precommit"]==FORECAST and plan["program"]==PROGRAM and plan["input"]==INPUT,"release scope")
    check(re.fullmatch("[0-9a-f]{40}",plan["prediction_commit"]) and plan["prediction_commit"]!=FORECAST,"prediction commit")
    check(sha(train.read_bytes())==TRAIN,"training projection identity")
    seal=plan["seal"];pairs=plan["comparisons"];triples=plan["triples"]
    raw=(evidence/"seal.json").read_bytes()
    check(sha(raw)==seal,"prediction manifest")
    meta=json.loads(raw,object_pairs_hook=distinct)
    roster(meta['outputs'],pairs,triples)
    check(meta["input"]==INPUT and meta["program"]==PROGRAM,"model identity")
    if "arms" in plan:check(sorted(plan["arms"])==sorted(meta["outputs"]),"declared roster")
    check("comparisons"not in meta or meta["comparisons"]==pairs,"paired seal order")
    check(json.loads((private/"identity.json").read_bytes())["order_commitment"]==ORDER,"fixed order")
    rows,pred,m,key=validate(root,"test",private,evidence,seal,PROGRAM,INPUT,pairs)
    check(denominators(rows)==DIMS,"dimensions")
    out.mkdir(mode=0o700)
    def save(k,r):
        p=out/("propara_test_"+k+".json")
        print(k,write(p,jsonb(r)),flush=True)
        return p
    a=save("primary",score(root,"test",private,evidence,seal,PROGRAM,INPUT,pairs))
    primary=json.loads(a.read_bytes())
    b=save("second",second(root,evidence,seal,PROGRAM,INPUT,primary))
    z=diagnostic(train,root,"test",private,evidence,seal,PROGRAM,INPUT,a,b,triples)
    c=save("attribution",z)
    u=previous(root,"test",private,evidence,seal,PROGRAM,INPUT,a,b,c)
    save("cross",u)
    v=partition(primary,z,u,pred,references(root,'test',rows))
    save("partition",v)
    return primary,z,u,v

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    for k in ("train","root","private","evidence","release","out"):ap.add_argument(k,type=Path)
    execute(**vars(ap.parse_args()))
