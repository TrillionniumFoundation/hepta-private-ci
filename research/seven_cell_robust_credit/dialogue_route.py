"""Freeze all per-turn requests from free text. No access to the paid history or the scorer."""
import json
from pathlib import Path
import sys
from dialogue_credit import apply_tree,model,visible_features
from dialogue_native import Native,CELLS
from dialogue_text import router,load_readout,predict
from dialogue_source import HERE,check,digest,dump,put,read

CREDIT="c9d4c3635f5e31c394bfd73fce1f670956789cba0a61da15a0a813dc898a2c7e"
RULES="0fa97abc668389c72ff9a34d581a64600e67f941b587b769988bb0c46873de62"
ARMS=("free","full","cell","coarse","leaf","fixed","margin","boost")
EXTRA=("Bmargin","selected")


def credit():
    path=HERE/"dialogue_a.json"
    check(digest(path)==CREDIT and digest(HERE/"DIALOGUE_RULES.md")==RULES,"protocol")
    ref=json.loads(path.read_bytes())
    check(all(digest(HERE/q)==k for q,k in ref["source"].items()),"frozen A")
    return ref


def load_state(folder,api):
    ref=credit()
    path=folder/"policy.json"
    check(digest(path)==ref["policy"],"selection input")
    learned=json.loads(path.read_bytes())
    table=learned["table"]
    words=[api.vote(table,g) for g in range(CELLS)]
    check(words==ref["words"],"HIA voting")
    return learned,words


def route(api,models,prior,free,dest,*extra):
    dest.mkdir(mode=0o700)
    learned,votes=load_state(prior,api)
    lock=model()
    lookup,seen=router(models,lock)
    schema=json.loads((free/"schema.json").read_bytes())
    rows=list(read(free/"turns"))
    scores,predictions=predict(load_readout(models,"free",lock),rows,[[]]*len(rows),schema,lookup)
    features=[visible_features(c,row,schema) for c,row in zip(scores,rows,strict=True)]
    estimate=apply_tree(learned["boosting"],features)
    orders={k:bytearray() for k in ARMS}
    validation=None
    if extra:
        held,expected=extra
        check(digest(held)==expected,"B manifest")
        validation=json.loads(held.read_bytes())["decision"]
        check(validation["keep"] in ("cell","full") and -1<=validation["margin"]<=1024,"B decision")
        orders.update({k:bytearray() for k in EXTRA})
    with (dest/"proposals").open("xb") as output:
        for i,(row,scores_i,x,guess) in enumerate(zip(rows,scores,features,predictions,strict=True)):
            _,_,_,clock,services,_=row
            g=api.identify(scores_i,clock,len(services))
            w=votes[g]
            choices=dict(free=False,full=True,cell=w&1,coarse=w&2,leaf=w&4,fixed=x[0]<=512,
                         margin=x[0]<=learned["threshold"],boost=estimate[i]>0)
            if validation:
                choices.update(Bmargin=x[0]<=validation["margin"],selected=choices[validation["keep"]])
            for key,val in choices.items():
                orders[key].append(int(clock>0 and bool(val)))
            output.write(dump([i,guess,x[0],int(any(s not in seen for s in services)),g]))
    for name,vector in orders.items():
        put(dest/(name+".bin"),vector)
    return dict(sha=digest(dest/"proposals"),orders={k:digest(dest/(k+".bin")) for k in orders},
                free=digest(free/"turns"),schema=digest(free/"schema.json"),prior=CREDIT,
                calls=dict(api.calls),n=len(rows),validation=validation,source=digest(Path(__file__)))


if __name__=="__main__":
    api=Native(Path(sys.argv[1]))
    try:
        print(json.dumps(route(api,*map(Path,sys.argv[2:7]),*sys.argv[7:]),sort_keys=True,indent=2))
    finally:
        api.close()
