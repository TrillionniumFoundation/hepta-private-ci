"""Read only pinned existing data; no graph, decoder or scientific import."""
from fractions import Fraction as Q
from retained_arrays import identity, layout, same
from retained_originals import Originals
import recovery_pins as pins
from exact_arithmetic import Invalid
from terminal_problem import Problem

VISIBLE = tuple(i for i in range(64) if (i//8+i%8)%2 == 0)
MISSING = tuple(i for i in range(64) if i not in VISIBLE)
PRICE = Q.from_float(0.0005)


def normalized(values):
    words = tuple(Q.from_float(x) for x in values)
    if any(x < 0 for x in words) or sum(words,Q()) <= 0:
        raise Invalid("A finite nonnegative saved law with positive total mass")
    total = sum(words,Q())
    return tuple(x/total for x in words), {"raw_dyadic_words":words,
            "raw_total_mass":total,"normalization_factor":1/total}


def first_return(originals, scope, label):
    rows = [r for r in originals.rows if r["phase"]=="returned_call"
            and r.get("scope")==scope and r["kind"]=="terminal" and r["label"]==label]
    if not rows:
        raise Invalid("Missing original first terminal return")
    row = min(rows,key=lambda r:r["sequence"])
    original = row["original"]
    raw = originals.raw["science/data/"+original["path"]]
    if identity(raw)!={k:original[k] for k in ("bytes","sha256")} or original["bytes_retained"] is not True:
        raise Invalid("Complete retained terminal return identity")
    leaf = originals.returned(row)
    if leaf.get("__type__")!="observation_terminal.TerminalTape":
        raise Invalid("Retained terminal type")
    return leaf, {"sequence":row["sequence"],"original":original}


def first_values(originals, scope):
    suffix = "_"+scope+"_evaluated_values.npz"
    rows = [r for r in originals.rows if r["phase"]=="retained_arrays" and r["path"].endswith(suffix)]
    if not rows:
        raise Invalid("Missing original first saved evaluation")
    row = min(rows,key=lambda r:r["sequence"])
    a = originals.arrays("science/data/"+row["path"])
    layout(a["values"],(2,))
    return {"ndu_word":Q.from_float(a["values"].values[0]),
            "external_ce_word":Q.from_float(a["values"].values[1]),"original":row}


def admit(raw, store):
    original = Originals(raw,store)
    anchor_raw = original.raw["qualified_input/data/ANCHOR.npz"]
    if identity(anchor_raw)!=pins.ANCHOR:
        raise Invalid("Immutable qualified derived anchor")
    fixed = original.arrays("qualified_input/data/ANCHOR.npz")
    labels = tuple(layout(fixed["score_labels"],(3,),"<i8").values)
    image_array = layout(fixed["score_images"],(3,32))
    observed = layout(fixed["observed"],(2,64))
    if fixed["hard_reference_ce"].values != (pins.HARD_REFERENCE,):
        raise Invalid("The old hard reference must remain unchanged")
    images = tuple(tuple(Q.from_float(image_array.at(j,k)) for k in range(32)) for j in range(3))
    bayes = original.extra("query_preparation","bayes")
    layout(bayes["event_probability"],(2,2))
    for name in ("posterior_minus","posterior_plus"):
        layout(bayes[name],(2,3))
    leaves = {}
    for event in range(2):
        leaves[("query",event)] = first_return(original,"query_training",str(event))
    leaves[("static",0)] = first_return(original,"static_preparation","0")
    histories = []
    laws = []
    for row in range(2):
        event, event_info = normalized(tuple(bayes["event_probability"].at(row,e) for e in range(2)))
        item = {"context":row,"event_normalization":event_info}
        root_beta = None
        posterior_betas = []
        for mode, branch in (("static",0),("query",0),("query",1)):
            leaf, reference = leaves[(mode,branch)]
            for name,shape in (("image",(2,64)),("probabilities",(2,10)),("prior",(2,3)),
                               ("difference",(2,3,64)),("value",(2,))):
                layout(leaf[name],shape)
            if tuple(leaf["labels"])!=labels or tuple(leaf["support"]["labels"])!=labels:
                raise Invalid("Retained complete joint target labels")
            if not same(leaf["support"]["missing_images"],image_array):
                raise Invalid("Retained complete joint image support")
            if mode=="query" and not same(leaf["prior"],bayes["posterior_minus" if branch==0 else "posterior_plus"]):
                raise Invalid("Retained posterior words")
            visible_errors = []
            for target in range(3):
                errors = []
                for coordinate in VISIBLE:
                    if leaf["image"].at(row,coordinate)!=observed.at(row,coordinate):
                        raise Invalid("The original visible image was not copied")
                    error = Q.from_float(leaf["difference"].at(row,target,coordinate))
                    if error != 0:
                        raise Invalid("The actual completion profile has zero visible target error")
                    errors.append(error*error)
                visible_errors.append(sum(errors,Q()))
            beta, beta_info = normalized(tuple(leaf["prior"].at(row,j) for j in range(3)))
            pi, pi_info = normalized(tuple(leaf["probabilities"].at(row,k) for k in range(10)))
            name = mode+"_context"+str(row)+"_event"+str(branch)
            problem = Problem(name,beta,labels,images,tuple(visible_errors))
            pixels = tuple(Q.from_float(leaf["image"].at(row,k)) for k in MISSING)
            if any(not 0 <= x <= 1 for x in pixels):
                raise Invalid("Saved missing pixels outside the unit cube")
            weight = Q(1,2) if mode=="static" else Q(1,2)*event[branch]
            histories.append({"problem":problem,"mode":mode,"context":row,"event":branch,
                "weight":weight,"work":19 if mode=="static" else 37,"saved_pixels":pixels,
                "saved_token_law":pi,"saved_terminal_value":Q.from_float(leaf["value"].at(row)),
                "beta_normalization":beta_info,"token_normalization":pi_info,"reference":reference})
            if mode=="static":
                root_beta = beta
            else:
                posterior_betas.append(beta)
        item["normalized_event_posterior_minus_root_prior"] = tuple(
            sum((event[e]*posterior_betas[e][j] for e in range(2)),Q())-root_beta[j] for j in range(3))
        laws.append(item)
    if len(histories)!=6 or sum(len(h["problem"].candidate_tokens) for h in histories)>18:
        raise Invalid("Fixed six-history and at-most-eighteen-action work domain")
    for mode in ("query","static"):
        if sum((h["weight"] for h in histories if h["mode"]==mode),Q())!=1:
            raise Invalid("Exact global context/event normalization")
    report = {"original_archive":pins.ARCHIVE,"original_source_commit":pins.COMMIT,
        "original_source_manifest":pins.SCIENCE,"qualified_anchor":pins.ANCHOR,
        "anchor_seal":pins.ANCHOR_SEAL,"hard_reference_ce_word":Q.from_float(pins.HARD_REFERENCE),
        "law_profile":"Exact real law defined by separately normalized saved binary64 beta, event and saved token words; not an IEEE graph enclosure.",
        "conditional_law_normalizations":laws,
        "saved_initial_query":first_values(original,"query_training"),
        "saved_initial_static":first_values(original,"static_preparation"),
        "decoded_npz_count":len(original.cache),"new_model_calls":0,"new_reverse_calls":0,
        "new_data":0,"old_scientific_replays":0}
    store.save("SAVED_INPUT_ADMISSION.json",report)
    return histories,report
