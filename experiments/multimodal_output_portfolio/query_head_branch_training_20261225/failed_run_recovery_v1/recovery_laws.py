"""Independent full saved-law reconstruction; no physical, decoder or reverse call."""
import math
from retained_arrays import layout, same, plain
import recovery_pins as p


def pool(values):
    return -math.log(math.fsum(math.exp(-p.ETA*x) for x in values)/len(values))/p.ETA


def check_leaf(leaf, fixed, belief):
    for name,shape in (("outputs",(2,42)),("image",(2,64)),("probabilities",(2,10)),
            ("prior",(2,3)),("difference",(2,3,64)),("log_moment",(2,)),("value",(2,))):
        layout(leaf[name],shape)
    labels=tuple(fixed["score_labels"].values)
    if leaf["labels"]!=labels or leaf["support"]["labels"]!=labels:
        raise ValueError("Original offline target labels")
    if not same(leaf["support"]["missing_images"],fixed["score_images"]) or not same(leaf["prior"],belief):
        raise ValueError("Joint target support/belief words")
    missing=[i for i in range(64) if (i//8+i%8)%2==1]
    visible=[i for i in range(64) if i not in missing]
    for row in range(2):
        if any(leaf["image"].at(row,i)!=fixed["observed"].at(row,i) for i in visible):
            raise ValueError("Visible input was not copied")
        if abs(math.fsum(leaf["probabilities"].at(row,k) for k in range(10))-1)>p.TOLERANCE:
            raise ValueError("Saved categorical normalization")
        if any(not 0<=leaf["probabilities"].at(row,k)<=1 for k in range(10)):
            raise ValueError("Categorical support")
        if abs(math.fsum(belief.at(row,k) for k in range(3))-1)>p.TOLERANCE:
            raise ValueError("Saved target law normalization")
        if any(not 0<=belief.at(row,k)<=1 for k in range(3)):
            raise ValueError("Target law support")
        if leaf["value"].at(row)!=-leaf["log_moment"].at(row)/p.ETA:
            raise ValueError("Saved terminal value/log-moment words")
        for target in range(3):
            for i in range(64):
                y=fixed["observed"].at(row,i) if i in visible else fixed["score_images"].at(target,missing.index(i))
                if leaf["difference"].at(row,target,i)!=leaf["image"].at(row,i)-y:
                    raise ValueError("Saved image/target difference words")


def complete_law(originals, fixed, group, kind, label, log):
    work=37 if kind=="query" else 19
    bayes=originals.extra("query_preparation","bayes")
    n=2 if kind=="query" else 1
    leaves=[group["terminal"][str(i)] for i in range(n)]
    for event,leaf in enumerate(leaves):
        belief=bayes["posterior_plus" if event else "posterior_minus"] if kind=="query" else leaf["prior"]
        check_leaf(leaf,fixed,belief)
    atoms=[]
    for row in range(2):
        for event,leaf in enumerate(leaves):
            event_mass=bayes["event_probability"].at(row,event) if kind=="query" else 1.
            for target in range(3):
                # Independent scalar summation on retained differences, not a decoder.
                quality=1-math.fsum(leaf["difference"].at(row,target,i)**2 for i in range(64))/64
                for token in range(10):
                    mass=event_mass*leaf["prior"].at(row,target)*leaf["probabilities"].at(row,token)
                    reward=.5*(token==leaf["labels"][target])+.5*quality-work*p.PRICE
                    atoms.append([row,event,target,token,mass,work,reward])
    log.save(label+"_COMPLETE_ATOMS.json",{"rows":atoms,"original_value_arrays":group["values_original"],
        "terminal_return_references":group["references"]})
    masses=[math.fsum(r[4] for r in atoms if r[0]==row) for row in range(2)]
    independent=-math.log(math.fsum(r[4]*math.exp(-p.ETA*r[6]) for r in atoms)/2)/p.ETA
    expected_ndu,expected_ce=group["values"]["values"].values
    saved_ndu=layout(group["values"]["ndu_rows"],(2,)).values
    saved_external=layout(group["values"]["external_rows"],(2,)).values
    source_ndu=tuple((group["implicit"][str(row)]["value"] if kind=="query" else leaves[0]["value"].at(row))
                     -19*p.PRICE for row in range(2))
    recovered_ndu=pool(source_ndu)
    record={"rows":len(atoms),"masses":masses,"independent_ce":independent,"saved_ce":expected_ce,
        "ce_error":abs(independent-expected_ce),"saved_ndu":expected_ndu,"ndu_from_saved_kernel_returns":recovered_ndu,
        "ndu_error":abs(recovered_ndu-expected_ndu),"ndu_row_word_equality":source_ndu==saved_ndu,
        "saved_external_pool_error":abs(pool(saved_external)-expected_ce),
        "path_work":[work],"complete_terminal_returns":plain(leaves),
        "new_kernel_calls":0,"new_head_calls":0,"new_gradients":0}
    log.save(label+"_RECOVERED_VALUES.json",record)
    log.event("complete_saved_law_before_assert",label=label,summary={k:v for k,v in record.items() if k!="complete_terminal_returns"})
    if (max(abs(x-1) for x in masses)>p.TOLERANCE or record["ce_error"]>p.TOLERANCE
            or record["ndu_error"]>p.TOLERANCE or record["saved_external_pool_error"]>p.TOLERANCE
            or not record["ndu_row_word_equality"]):
        raise ValueError("Saved complete law or pooled NDU exceeds unchanged tolerance")
    return {k:v for k,v in record.items() if k!="complete_terminal_returns"}


def recover(originals, fixed, values, log):
    labels=("bare","query_initial","query_trained","static_initial","static_trained")
    kinds=("static","query","query","static","static")
    result={name:complete_law(originals,fixed,value,kind,name,log)
            for name,kind,value in zip(labels,kinds,values)}
    if sum(x["rows"] for x in result.values())!=420:
        raise ValueError("Complete five-candidate atom count")
    return result
