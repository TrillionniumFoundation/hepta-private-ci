#!/usr/bin/env python3
"""Independent NumPy replay of frozen original-input structural baselines."""
import argparse
import hashlib
import json
import math
import os
import time
import traceback
from pathlib import Path
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np

SOURCE_SHA = "2ae6eae47e01f7ecd300c56a6dbb39d4bb8cc6d9acb5cdf23881b34a79a63fbf"
PROTOCOL_SHA = "eadcca69813e4ce80df2b9861649e0bdc4bc455036d0ef929aea04b441787dff"
INPUT_HASHES = {
    "result.json": "7943a92e405e43d8d62f0c6489a36e09fda1b1c739cb7406ef544b4d8f894a8a",
    "artifact-manifest.json": "b267b3186bff6b03ca01eda00784e3c6b864eb429f27e852c348885156764bde",
    "request_tables.npz": "3061deb4d94baa68e91593e06c71e65b1e068fe7dcb03186ec49b94fbe3e958e"}
DIMS, ORDERS = (32, 32, 36, 108), (64, 128, 256)
METHODS = ("text_support60", "text_support64", "posterior_support60", "posterior_support64")
PAIRS = (("posterior_support60", "text_support60"), ("posterior_support64", "text_support64"),
         ("text_support64", "text_support60"), ("posterior_support64", "posterior_support60"))
COUNTS = {"exact_array_checks": 0, "numeric_array_checks": 0, "likelihood_values": 0,
          "posterior_argmax_decisions": 0, "output_portfolios": 0, "neural_reference_requests": 0}
ERRORS = {}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def exact(actual, expected, label):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape or not np.array_equal(a, b):
        raise AssertionError(label + ": exact mismatch")
    COUNTS["exact_array_checks"] += 1


def near(actual, expected, label, atol=2e-10, rtol=2e-13):
    a, b = np.asarray(actual), np.asarray(expected)
    if a.shape != b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise AssertionError(label + ": geometry/nonfinite")
    maximum = float(np.max(np.abs(a-b))) if a.size else 0.
    category = label.split("/")[0]
    ERRORS[category] = max(ERRORS.get(category, 0.), maximum)
    if not np.allclose(a, b, atol=atol, rtol=rtol):
        raise AssertionError(label + ": numeric mismatch " + str(maximum))
    COUNTS["numeric_array_checks"] += 1


def compare_json(actual, expected, label):
    if isinstance(expected, dict):
        if set(actual) != set(expected):
            raise AssertionError(label + ": JSON keys differ")
        for key in expected:
            compare_json(actual[key], expected[key], label + "/" + key)
    elif isinstance(expected, list):
        near(actual, expected, label, atol=2e-12, rtol=2e-12)
    elif isinstance(expected, float):
        near(actual, expected, label, atol=2e-12, rtol=2e-12)
    elif actual != expected:
        raise AssertionError(label + ": JSON scalar differs")


def scalar_dictionary():
    factors, tokens, arrays = [], [], [[] for _ in range(4)]
    t = np.arange(32, dtype="float64")/32.
    y, x = np.mgrid[-1:1:6j, -1:1:6j]
    for index in range(64):
        a, b, c = index//16, (index//4)%4, index%4
        factors.append((a,b,c))
        token = [a,b,c,(a+b+c)%8]
        tokens.append(token)
        text = np.zeros((4,8), dtype="float32")
        text[np.arange(4), token] = 1
        amplitude = .4 + .15*c
        center_x, center_y = (a-1.5)/2, (b-1.5)/2
        arrays[0].append(text.ravel())
        arrays[1].append(amplitude*np.sin(2*np.pi*((a+1)*t+b/4)))
        arrays[2].append((amplitude*np.exp(-((x-center_x)**2+(y-center_y)**2)/.25)).ravel())
        frames = []
        for k in range(3):
            frames.append(amplitude*np.exp(-((x-center_x-.15*k*(c-1.5))**2+(y-center_y)**2)/.25))
        arrays[3].append(np.asarray(frames).ravel())
    clean = [np.asarray(v) for v in arrays]
    emitted = [np.log(.9*clean[0].astype("float64")+.1/8).astype("float32")]
    emitted.extend(v.astype("float32") for v in clean[1:])
    return np.asarray(factors), np.asarray(tokens), clean, emitted


def log_density_replay(rss, missing, sigma, weights):
    """Alternative logaddexp reduction, without calling the experiment implementation."""
    n, _, candidates = rss.shape
    result = np.full((n,4,candidates), math.log(.15))
    for m, dimension in enumerate(DIMS):
        active = np.flatnonzero(~missing[:,m])
        normal = np.log(weights/2.) + math.log(.85) - dimension*np.log(sigma) - dimension/2*math.log(2*math.pi)
        for begin in range(0,len(active),32):
            rows = active[begin:begin+32]
            terms = normal[None,None,:] - .5*rss[rows,m,:,None]/np.square(sigma)[None,None,:]
            result[rows,m] = np.logaddexp.reduce(terms, axis=-1)
    return result


def portfolio_metrics(outputs, targets, tokens, clean, true):
    n = len(true)
    logits = outputs[0].astype("float64").reshape(n,4,8)
    lp = logits-np.logaddexp.reduce(logits,axis=-1,keepdims=True)
    labels = targets[0].reshape(n,4,8).argmax(-1)
    ce = -lp[np.arange(n)[:,None],np.arange(4)[None,:],labels].mean(1)/math.log(8)
    text_distance = np.zeros((n,64))
    for j in range(4):
        text_distance -= lp[:,j,tokens[:,j]]/4.
    decoded = [text_distance.argmin(1)]
    losses = [ce]
    for m in range(1,4):
        prediction = outputs[m].astype("float64")
        target = targets[m].astype("float64")
        losses.append(np.square(prediction-target).mean(1)/(1. if m==1 else .25))
        dist = np.square(prediction[:,None]-clean[m].astype("float32").astype("float64")[None]).sum(-1)
        decoded.append(dist.argmin(1))
    decoded = np.stack(decoded,1)
    losses = np.stack(losses,1)
    q = np.exp(-losses)
    utility = .55*np.mean(q,axis=1)+.45*np.prod(q,axis=1)
    correct = decoded==true[:,None]
    return {"decoded_factor":decoded,"losses":losses,"utility":utility,
            "modality_correct":correct,"all4correct":correct.all(1),"all4agree":(decoded==decoded[:,:1]).all(1)}


def metrics(raw, mask=None):
    if mask is None: mask=np.ones(len(raw["utility"]),dtype="bool")
    n=int(mask.sum())
    return {"requests":n,"utility":float(raw["utility"][mask].mean()) if n else None,
            "losses":raw["losses"][mask].mean(0).tolist() if n else None,
            "modality_accuracy":raw["modality_correct"][mask].mean(0).tolist() if n else None,
            "all4correct":float(raw["all4correct"][mask].mean()) if n else None,
            "all4agree":float(raw["all4agree"][mask].mean()) if n else None}


def paired(left,right):
    u=left["utility"].astype("float64")-right["utility"].astype("float64")
    c=left["all4correct"].astype("int8")-right["all4correct"].astype("int8")
    a=left["all4agree"].astype("int8")-right["all4agree"].astype("int8")
    counts={f"left{x}_right{y}":int(((left["all4correct"]==x)&(right["all4correct"]==y)).sum())
            for x in (0,1) for y in (0,1)}
    return {"utility_difference":u,"all4correct_difference":c,"all4agree_difference":a}, {
        "mean_utility_difference":float(u.mean()),"all4correct_difference":float(c.mean()),
        "all4agree_difference":float(a.mean()),"paired_correctness_counts":counts}


def ledger_counts(missing_by_split):
    counts = {}
    def add(name,value): counts[name]=counts.get(name,0)+int(value)
    add("sigma_mapping_multiplications",sum(ORDERS))
    add("sigma_mapping_additions",sum(ORDERS))
    for missing in missing_by_split:
        n=len(missing)
        add("missingness_zero_comparisons",n*sum(DIMS))
        add("missingness_boolean_reductions",n*(sum(DIMS)-4))
        add("rss_subtractions",n*64*sum(DIMS))
        add("rss_multiplications",n*64*sum(DIMS))
        add("rss_reduction_additions",n*64*(sum(DIMS)-4))
        add("text_candidate_index_reads",n*256)
        add("text_candidate_additions",n*192)
        add("text_argmax_comparisons",n*(59+63))
        rows=int((~missing).sum())*64
        for order in ORDERS:
            add("quadrature_setup_divisions",2*order)
            add("quadrature_setup_multiplications",6*order)
            add("quadrature_setup_logarithms",2*order+3)
            add("quadrature_setup_additions_subtractions",12*order)
            add("quadrature_multiplications",rows*order)
            add("quadrature_subtractions",2*rows*order)
            add("quadrature_exp",rows*order)
            add("quadrature_max_comparisons",rows*(order-1))
            add("quadrature_sum_additions",rows*(order-1))
            add("quadrature_log",rows)
            add("quadrature_final_additions",rows)
            for support in (60,64):
                add("joint_loglik_additions",n*64*3)
                add("posterior_argmax_comparisons",n*(support-1))
                add("posterior_subtractions",n*support+n)
                add("posterior_exp",n*support)
                add("posterior_reduction_additions",n*(support-1))
                add("posterior_divisions",n*support)
                add("posterior_log",n+1)
                add("posterior_logevidence_additions",n)
        for _ in METHODS:
            for key,mult in {
                "text_loss_max_and_label_comparisons":56,"text_loss_subtractions":96,
                "text_loss_exp":32,"text_loss_sum_additions":31,"text_loss_divisions":2,
                "text_loss_target_gathers":4,"text_loss_negations":1,
                "semantic_text_template_gathers":256,"semantic_text_template_sum_additions":192,
                "semantic_text_template_mean_divisions":64,"semantic_text_template_negations":64,
                "semantic_text_argmin_comparisons":63}.items(): add(key,mult*n)
            add("text_loss_log",4*n+1)
            for d in DIMS[1:]:
                add("semantic_template_subtractions",n*64*d)
                add("semantic_template_multiplications",n*64*d)
                add("semantic_template_sum_additions",n*64*(d-1))
                add("semantic_template_mean_divisions",n*64)
                add("semantic_template_argmin_comparisons",n*63)
                add("continuous_loss_subtractions",n*d)
                add("continuous_loss_multiplications",n*d)
                add("continuous_loss_sum_additions",n*(d-1))
                add("continuous_loss_divisions",2*n)
            for key,mult in {"utility_negations":4,"utility_exp":4,"utility_additions":4,
                "utility_multiplications":5,"utility_divisions":1,"semantic_correctness_comparisons":8,
                "semantic_correctness_boolean_reductions":6}.items(): add(key,mult*n)
    return counts


def audit(args):
    folder, prior_folder=Path(args.result_directory),Path(args.input_directory)
    for path,expected in ((args.source,SOURCE_SHA),(args.protocol,PROTOCOL_SHA)):
        if sha(path)!=expected: raise AssertionError("frozen scientific source")
    for name,expected in INPUT_HASHES.items():
        if sha(prior_folder/name)!=expected: raise AssertionError("frozen prior input "+name)
    if sha(folder/"result.json")!=args.expected_result_sha:
        raise AssertionError("actual result receipt")
    result=json.loads((folder/"result.json").read_text())
    manifest=json.loads((folder/"artifact-manifest.json").read_text())
    files={v["path"]:v for v in manifest["files"]}
    expected_files={"dictionary.npz","quadrature_rules.npz","evidence_iid.npz","evidence_ood.npz","result.json"}
    if set(files)!=expected_files or {path.name for path in folder.iterdir() if path.is_file()}!=expected_files|{"artifact-manifest.json"}:
        raise AssertionError("complete artifact set")
    for name,item in files.items():
        if sha(folder/name)!=item["sha256"] or (folder/name).stat().st_size!=item["bytes"]:
            raise AssertionError("manifest binding "+name)
    if result["protocol"]!="original-input-structural-semantics-v1" or not result["complete"]:
        raise AssertionError("prospective completion")
    if result["source_sha256"]!=SOURCE_SHA or result["protocol_sha256"]!=PROTOCOL_SHA:
        raise AssertionError("scientific source identities")
    if result["orders"]!=list(ORDERS) or result["primary_order"]!=256 or result["methods"]!=list(METHODS):
        raise AssertionError("fixed methods/orders")
    if any(result[k]!=0 for k in ("training_steps","neural_linear_calls","neural_linear_macs")) or result["old_gate_changed"]:
        raise AssertionError("inference/training scope")
    if not result["support64_is_known_analytic_dictionary"]:
        raise AssertionError("structural knowledge scope")
    factors,tokens,clean,emitted=scalar_dictionary()
    with np.load(folder/"dictionary.npz",allow_pickle=False) as d:
        exact(d["factors"],factors,"dictionary/factors")
        exact(d["tokens"],tokens,"dictionary/tokens")
        for m in range(4):
            near(d[f"clean_{m}"],clean[m],"dictionary/clean",atol=3e-15,rtol=3e-15)
            exact(d[f"emitted_{m}"],emitted[m],"dictionary/emitted")
    rules={}
    with np.load(folder/"quadrature_rules.npz",allow_pickle=False) as d:
        for q in ORDERS:
            nodes,weights=np.polynomial.legendre.leggauss(q)
            sigma=(.45+.03)/2+((.45-.03)/2)*nodes
            for k,v in (("nodes",nodes),("weights",weights),("sigma",sigma)):
                exact(d[f"q{q}_{k}"],v,"quadrature/rule")
            if min(weights)<=0 or not np.all((sigma>.03)&(sigma<.45)):
                raise AssertionError("quadrature geometry")
            rules[q]=(sigma,weights)
    prior=json.loads((prior_folder/"result.json").read_text())
    split_summary, missing_by_split = {}, []

    with np.load(prior_folder/"request_tables.npz",allow_pickle=False) as old:
        for split in ("iid","ood"):
            report=result["evaluation"][split]
            with np.load(folder/f"evidence_{split}.npz",allow_pickle=False) as e:
                xs=[old[f"{split}_input_{m}"] for m in range(4)]
                ys=[old[f"{split}_target_{m}"] for m in range(4)]
                true=old[f"{split}_target_factor"].astype("uint8")
                n=len(true)
                if n!=512: raise AssertionError("original split size")
                exact(e["true_factor"],true,"raw/target factor")
                for m in range(4):
                    exact(e[f"input_{m}"],xs[m],"raw/input")
                    exact(e[f"target_{m}"],ys[m],"raw/target")
                    exact(ys[m],clean[m][true].astype("float32"),"dictionary/clean target")
                missing=np.stack([np.all(x==0,axis=1) for x in xs],axis=1)
                missing_by_split.append(missing)
                exact(e["missing"],missing,"raw/missing")
                exact(e["missing_count"],missing.sum(1),"raw/missing count")
                exact(report["missing_per_modality"],missing.sum(0),"summary/missing modality")
                exact(report["missing_count_histogram"],np.bincount(missing.sum(1),minlength=5),"summary/missing histogram")
                rss=np.empty((n,4,64),dtype="float64")
                for m in range(4):
                    delta=xs[m].astype("float64")[:,None]-clean[m][None]
                    rss[:,m]=np.einsum("nkd,nkd->nk",delta,delta,optimize=False)
                near(e["rss"],rss,"rss/recomputed")
                text=xs[0].astype("float64").reshape(n,4,8)
                scores=np.zeros((n,64))
                for j in range(4): scores+=text[:,j,tokens[:,j]]
                near(e["text_scores"],scores,"text/scores",atol=1e-14,rtol=1e-14)
                actions={}
                for support in (60,64):
                    chosen=scores[:,:support].argmax(1)
                    exact(e[f"text_support{support}__selection_factor"],chosen,"text/argmax")
                    if not np.all(chosen[missing[:,0]]==0): raise AssertionError("text missing tie")
                    actions[f"text_support{support}"]=chosen
                saved_posteriors={}
                for order in ORDERS:
                    ll=log_density_replay(rss,missing,*rules[order])
                    near(e[f"q{order}__log_likelihood"],ll,"likelihood/logaddexp replay")
                    COUNTS["likelihood_values"]+=ll.size
                    joint=ll.sum(1)
                    for support in (60,64):
                        stem=f"q{order}_support{support}"
                        chosen=joint[:,:support].argmax(1)
                        z=joint[:,:support]-joint[np.arange(n),chosen][:,None]
                        p=np.exp(z); p/=p.sum(1,keepdims=True)
                        full=np.zeros((n,64)); full[:,:support]=p
                        evidence=np.logaddexp.reduce(joint[:,:support],axis=1)-math.log(support)
                        near(e[stem+"__joint_log_likelihood"],joint,"posterior/joint scores")
                        near(e[stem+"__posterior"],full,"posterior/normalized",atol=2e-11,rtol=2e-11)
                        near(e[stem+"__log_evidence"],evidence,"posterior/log evidence")
                        exact(e[stem+"__factor"],chosen,"posterior/argmax")
                        near(full.sum(1),np.ones(n),"posterior/normalization",atol=1e-14,rtol=1e-14)
                        if not np.all(chosen[missing.all(1)]==0): raise AssertionError("all missing tie")
                        COUNTS["posterior_argmax_decisions"]+=n
                        saved_posteriors[(order,support)]=(e[stem+"__posterior"],e[stem+"__factor"])
                        qr=report["quadrature"][str(order)]["supports"][str(support)]
                        near(qr["map_factor_accuracy"],(chosen==true).mean(),"summary/quadrature accuracy")
                        exact(qr["zero_prob_true"],int((e[stem+"__posterior"][np.arange(n),true]==0).sum()),"summary/zero posterior")
                        if order==256: actions[f"posterior_support{support}"]=chosen
                for order in (64,128):
                    error=np.abs(e[f"q{order}__log_likelihood"]-e["q256__log_likelihood"]).max(axis=(1,2))
                    exact(e[f"q{order}_vs256__maximum_loglik_difference"],error,"convergence/likelihood raw")
                    for support in (60,64):
                        p,a=saved_posteriors[(order,support)]
                        p0,a0=saved_posteriors[(256,support)]
                        l1=np.abs(p-p0).sum(1); changed=a!=a0
                        stem=f"q{order}_vs256_support{support}"
                        exact(e[stem+"__posterior_l1"],l1,"convergence/posterior raw")
                        exact(e[stem+"__map_changed"],changed,"convergence/argmax raw")
                        compare_json(report["numerical_convergence"][stem],{
                            "maximum_absolute_loglik_difference":float(error.max()),
                            "maximum_posterior_l1":float(l1.max()),
                            "map_changed_requests":int(changed.sum()),
                            "primary_order_is_predeclared":True},"summary/convergence")
                native={}
                for method in METHODS:
                    chosen=actions[method]
                    outputs=[emitted[m][chosen] for m in range(4)]
                    exact(e[method+"__factor"],chosen,"outputs/chosen factor")
                    for m in range(4): exact(e[method+f"__output_{m}"],outputs[m],"outputs/emitted template")
                    calculated=portfolio_metrics(outputs,ys,tokens,clean,true)
                    raw={key:e[method+"__"+key] for key in calculated}
                    for key,value in calculated.items():
                        if key in ("utility","losses"): near(raw[key],value,"quality/"+key,atol=2e-12,rtol=2e-12)
                        else: exact(raw[key],value,"outputs/"+key)
                    native[method]=raw
                    COUNTS["output_portfolios"]+=n
                    exact(raw["decoded_factor"],np.broadcast_to(chosen[:,None],(n,4)),"outputs/shared factor")
                    compare_json(report["methods"][method]["metrics"],metrics(raw),"summary/metrics")
                    groups={f"missing_count_{k}":metrics(raw,missing.sum(1)==k) for k in range(5)}
                    groups.update({f"text_missing_{int(k)}":metrics(raw,missing[:,0]==k) for k in (False,True)})
                    compare_json(report["methods"][method]["groups"],groups,"summary/groups")
                for left,right in PAIRS:
                    values,stats=paired(native[left],native[right])
                    stem=left+"_minus_"+right
                    for key,value in values.items(): exact(e[stem+"__"+key],value,"paired/raw")
                    compare_json(report["paired"][stem],stats,"summary/paired")
                references={(v["seed"],v["mode"],v["training_arm"]):v for v in report["neural_stop_references"]}
                if len(references)!=12: raise AssertionError("all neural frozen references")
                for entry in prior["runs"]:
                    seed,mode,arm=entry["seed"],entry["mode"],entry["training_arm"]
                    stem=f"{seed}_{mode}_{arm}_{split}_{arm}"
                    decoded=old[stem+"_factor"][0].astype("uint8")
                    correct=decoded==true[:,None]
                    reference={"decoded_factor":decoded,"utility":old[stem+"_utility"][0],
                               "losses":old[stem+"_loss"][0],"modality_correct":correct,
                               "all4correct":correct.all(1),"all4agree":(decoded==decoded[:,:1]).all(1)}
                    key=f"neural_{seed}_{mode}_{arm}"
                    for k,value in reference.items(): exact(e[key+"__"+k],value,"neural/reference")
                    saved=references[(seed,mode,arm)]
                    if saved["path"]!=[]: raise AssertionError("reference must be STOP")
                    compare_json(saved["metrics"],metrics(reference),"summary/neural")
                    for method in METHODS:
                        values,stats=paired(native[method],reference)
                        stem=method+"_minus_"+key
                        for k,value in values.items(): exact(e[stem+"__"+k],value,"paired/neural raw")
                        compare_json(saved["paired"][method],stats,"summary/neural paired")
                    COUNTS["neural_reference_requests"]+=n
                split_summary[split]={"requests":n,
                    "methods":{m:report["methods"][m] for m in METHODS},
                    "missing_count_histogram":report["missing_count_histogram"],
                    "missing_per_modality":report["missing_per_modality"],
                    "numerical_convergence":report["numerical_convergence"],
                    "paired":report["paired"],
                    "neural_stop_joint_correct":[references[k]["metrics"]["all4correct"] for k in sorted(references)]}

    expected_ops=ledger_counts(missing_by_split)
    if result["operations"]["source_level_element_operations"]!=expected_ops:
        raise AssertionError("source-level executed element ledger")
    expected_memory=8*512*(108+2*64*108+64)
    exact(result["operations"]["maximum_simultaneously_named_temporary_bytes"],expected_memory,"ledger/named temporary peak")
    if result["elapsed_seconds"]<0 or result["process_cpu_seconds"]<0 or result["os_peak_rss_kib"]<=0:
        raise AssertionError("actual CPU runtime receipt")
    return {"passed":True,"counts":COUNTS,"maximum_absolute_replay_errors":ERRORS,
        "verified_manifest_members":len(files),"result_sha256":sha(folder/"result.json"),
        "manifest_sha256":sha(folder/"artifact-manifest.json"),
        "source_sha256":SOURCE_SHA,"protocol_sha256":PROTOCOL_SHA,
        "independent_method":"Scalar-factor dictionary; einsum squared norms; logaddexp quadrature reduction; independent posterior and output/loss/factor replay. No experiment helper imported.",
        "numerical_acceptance":{"general_atol":2e-10,"general_rtol":2e-13,
            "posterior_atol":2e-11,"posterior_rtol":2e-11,"quality_atol":2e-12,"quality_rtol":2e-12,
            "argmax_disagreements_allowed":0},
        "element_operation_ledger":expected_ops,"maximum_named_temporary_bytes":expected_memory,
        "execution_receipt":{k:result[k] for k in ("elapsed_seconds","process_cpu_seconds","os_peak_rss_kib","numpy")},
        "evaluation":split_summary,
        "scope":[
            "This replays the finite quadrature implementations, not an exact-real or quantized-noise integration certificate.",
            "The 64-class analytic dictionary is privileged structural knowledge; OOD success is not learned compositional generalization.",
            "All four outputs share a chosen factor by construction. Agreement alone does not measure learned semantic alignment.",
            "Request examples are shared across twelve frozen neural references; they are not twelve independent experimental datasets.",
            "Reported element counts exclude library eigensolver internals, copies, allocation and Python overhead as declared; zero neural Linear MAC is not zero compute.",
            "Only the retained 512 IID and 512 OOD requests are numerically certified; this does not prove universal recovery."
        ]}


def main(args):
    started=time.perf_counter()
    out=Path(args.output)
    if out.exists(): raise ValueError("audit output must not already exist")
    out.parent.mkdir(parents=True,exist_ok=True)
    try:
        result=audit(args)
    except Exception as error:
        result={"passed":False,"failure":type(error).__name__+": "+str(error),
                "traceback":traceback.format_exc(),"counts":COUNTS,"maximum_absolute_replay_errors":ERRORS}
    result["analyzer_source_sha256"]=sha(__file__)
    result["audit_elapsed_seconds"]=time.perf_counter()-started
    out.write_text(json.dumps(result,indent=2,allow_nan=False)+chr(10))
    print(json.dumps({"passed":result["passed"],"failure":result.get("failure"),
                      "output":str(out),"bytes":out.stat().st_size,"sha256":sha(out),
                      "counts":result.get("counts"),"maximum_absolute_replay_errors":result.get("maximum_absolute_replay_errors"),
                      "audit_elapsed_seconds":result["audit_elapsed_seconds"]}))
    return 0 if result["passed"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("result-directory","input-directory","source","protocol","expected-result-sha","output"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(main(parser.parse_args()))
