#!/usr/bin/env python3
"""Frozen structural baselines on original noisy inputs; no training or neural inference."""
import argparse
import hashlib
import itertools
import json
import os
import resource
import time
import traceback
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
import numpy as np

RESULT_SHA = "7943a92e405e43d8d62f0c6489a36e09fda1b1c739cb7406ef544b4d8f894a8a"
MANIFEST_SHA = "b267b3186bff6b03ca01eda00784e3c6b864eb429f27e852c348885156764bde"
TABLE_SHA = "3061deb4d94baa68e91593e06c71e65b1e068fe7dcb03186ec49b94fbe3e958e"
DIMS, ORDERS, PRIMARY, CHUNK = (32, 32, 36, 108), (64, 128, 256), 256, 64
METHODS = ("text_support60", "text_support64", "posterior_support60", "posterior_support64")
SUPPORTS = {60: np.arange(60), 64: np.arange(64)}
PAIRS = (("posterior_support60", "text_support60"), ("posterior_support64", "text_support64"),
         ("text_support64", "text_support60"), ("posterior_support64", "posterior_support60"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    temp = Path(path).with_suffix(".tmp")
    temp.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    temp.replace(path)


class Operations:
    def __init__(self):
        self.counts, self.maximum_explicit_temporary_bytes = {}, 0

    def add(self, name, count):
        self.counts[name] = self.counts.get(name, 0) + int(count)

    def memory(self, *arrays):
        self.maximum_explicit_temporary_bytes = max(self.maximum_explicit_temporary_bytes,
                                                    sum(v.nbytes for v in arrays))

    def snapshot(self):
        return {"source_level_element_operations": dict(self.counts),
                "maximum_simultaneously_named_temporary_bytes": self.maximum_explicit_temporary_bytes,
                "scope": "Logical executed array-operation sizes, not hardware instructions; library eigensolvers, allocator, copying and Python overhead are separate."}


def dictionary():
    factors = np.asarray(list(itertools.product(range(4), repeat=3)))
    a, b, c = factors.T
    amp, phase = .4 + .15 * c, b / 4
    tokens = np.stack([a, b, c, (a + b + c) % 8], 1)
    text = np.eye(8, dtype="float32")[tokens].reshape(64, 32)
    t = np.arange(32) / 32
    audio = amp[:, None] * np.sin(2 * np.pi * ((a[:, None] + 1) * t + phase[:, None]))
    yy, xx = np.mgrid[-1:1:6j, -1:1:6j]
    cx, cy = (a - 1.5) / 2, (b - 1.5) / 2
    image = amp[:, None, None] * np.exp(-((xx - cx[:, None, None]) ** 2 + (yy - cy[:, None, None]) ** 2) / .25)
    video = np.stack([amp[:, None, None] * np.exp(-((xx - cx[:, None, None] - .15 * k * (c[:, None, None] - 1.5)) ** 2 + (yy - cy[:, None, None]) ** 2) / .25) for k in range(3)], 1)
    clean = [text, audio, image.reshape(64, -1), video.reshape(64, -1)]
    emitted = [np.log(.9 * text.astype("float64") + .1 / 8)] + [v.astype("float64") for v in clean[1:]]
    return factors, tokens, clean, emitted


def rss_table(inputs, clean, ops, guard):
    n = len(inputs[0])
    table = np.empty((n, 4, 64), dtype="float64")
    for m, dims in enumerate(DIMS):
        for start in range(0, n, CHUNK):
            guard()
            x = inputs[m][start:start + CHUNK].astype("float64")
            difference = x[:, None] - clean[m].astype("float64")[None]
            squared = difference * difference
            table[start:start + len(x), m] = squared.sum(-1)
            ops.add("rss_subtractions", len(x) * 64 * dims)
            ops.add("rss_multiplications", len(x) * 64 * dims)
            ops.add("rss_reduction_additions", len(x) * 64 * (dims - 1))
            ops.memory(x, difference, squared)
    return table


def likelihood(rss, missing, rule, ops, guard):
    sigma, weights = rule["sigma"], rule["weights"]
    q, n = len(sigma), len(rss)
    logweights = np.log(weights / 2)
    logsigma = np.log(sigma)
    inverse = 1 / (2 * sigma * sigma)
    ops.add("quadrature_setup_divisions", 2 * q)
    ops.add("quadrature_setup_multiplications", 2 * q)
    ops.add("quadrature_setup_logarithms", 2 * q + 3)
    log_missing, log_present, log_twopi = np.log(.15), np.log(.85), np.log(2 * np.pi)
    out = np.full((n, 4, 64), log_missing, dtype="float64")
    for m, dims in enumerate(DIMS):
        base = logweights - dims * logsigma - .5 * dims * log_twopi + log_present
        ops.add("quadrature_setup_multiplications", q)
        ops.add("quadrature_setup_additions_subtractions", 3 * q)
        active = np.flatnonzero(~missing[:, m])
        for start in range(0, len(active), CHUNK):
            guard()
            ids = active[start:start + CHUNK]
            values = base[None, None] - rss[ids, m, :, None] * inverse[None, None]
            maximum = values.max(-1)
            shifted = values - maximum[..., None]
            exponential = np.exp(shifted)
            reduced = exponential.sum(-1)
            out[ids, m] = np.log(reduced) + maximum
            rows = len(ids) * 64
            ops.add("quadrature_multiplications", rows * q)
            ops.add("quadrature_subtractions", 2 * rows * q)
            ops.add("quadrature_exp", rows * q)
            ops.add("quadrature_max_comparisons", rows * (q - 1))
            ops.add("quadrature_sum_additions", rows * (q - 1))
            ops.add("quadrature_log", rows)
            ops.add("quadrature_final_additions", rows)
            ops.memory(values, maximum, shifted, exponential, reduced)
    if not np.isfinite(out).all():
        raise ArithmeticError("nonfinite integrated likelihood")
    return out


def posterior(log_likelihood, support, ops):
    n, count = len(log_likelihood), len(support)
    joint = log_likelihood.sum(1)
    scores = joint[:, support]
    relative = scores.argmax(1)
    maxima = scores[np.arange(n), relative]
    exp = np.exp(scores - maxima[:, None])
    denominator = exp.sum(1)
    full = np.zeros((n, 64), dtype="float64")
    full[:, support] = exp / denominator[:, None]
    evidence = maxima + np.log(denominator) - np.log(count)
    ops.add("joint_loglik_additions", n * 64 * 3)
    ops.add("posterior_argmax_comparisons", n * (count - 1))
    ops.add("posterior_subtractions", n * count + n)
    ops.add("posterior_exp", n * count)
    ops.add("posterior_reduction_additions", n * (count - 1))
    ops.add("posterior_divisions", n * count)
    ops.add("posterior_log", n + 1)
    ops.add("posterior_logevidence_additions", n)
    ops.memory(joint, scores, exp, denominator, full)
    return joint, full, support[relative], evidence


def text_scores(x, tokens, ops):
    value = x.astype("float64").reshape(-1, 4, 8)
    scores = value[:, 0, tokens[:, 0]] + value[:, 1, tokens[:, 1]] + value[:, 2, tokens[:, 2]] + value[:, 3, tokens[:, 3]]
    ops.add("text_candidate_index_reads", len(x) * 64 * 4)
    ops.add("text_candidate_additions", len(x) * 64 * 3)
    return scores


def output_metrics(factor, emitted, clean, tokens, targets, true_factor, ops):
    predictions = [v[factor].astype("float32") for v in emitted]
    n = len(factor)
    logits = predictions[0].astype("float64").reshape(n, 4, 8)
    maximum = logits.max(-1, keepdims=True)
    lp = logits - maximum - np.log(np.exp(logits - maximum).sum(-1, keepdims=True))
    target_token = targets[0].reshape(n, 4, 8).argmax(-1)
    text_loss = -np.take_along_axis(lp, target_token[..., None], -1)[..., 0].mean(-1) / np.log(8.)
    scores = -np.stack([lp[:, j, tokens[:, j]] for j in range(4)]).mean(0)
    decoded, losses = [scores.argmin(1)], [text_loss]
    for name, count in {"text_loss_max_and_label_comparisons": 56*n, "text_loss_subtractions":96*n,
        "text_loss_exp":32*n,"text_loss_log":4*n+1,"text_loss_sum_additions":31*n,
        "text_loss_divisions":2*n,"text_loss_target_gathers":4*n,"text_loss_negations":n,
        "semantic_text_template_gathers":n*64*4,"semantic_text_template_sum_additions":n*64*3,
        "semantic_text_template_mean_divisions":n*64,"semantic_text_template_negations":n*64,
        "semantic_text_argmin_comparisons":n*63}.items():
        ops.add(name,count)
    for m in range(1, 4):
        pred, target = predictions[m].astype("float64"), targets[m].astype("float64")
        difference = pred[:, None] - clean[m].astype("float32").astype("float64")[None]
        squared = difference * difference
        distance = squared.mean(-1)
        decoded.append(distance.argmin(1))
        losses.append(np.square(pred - target).mean(-1) / (1. if m == 1 else .25))
        dims = DIMS[m]
        ops.add("semantic_template_subtractions", n*64*dims)
        ops.add("semantic_template_multiplications", n*64*dims)
        ops.add("semantic_template_sum_additions", n*64*(dims-1))
        ops.add("semantic_template_mean_divisions", n*64)
        ops.add("semantic_template_argmin_comparisons", n*63)
        ops.add("continuous_loss_subtractions", n*dims)
        ops.add("continuous_loss_multiplications", n*dims)
        ops.add("continuous_loss_sum_additions", n*(dims-1))
        ops.add("continuous_loss_divisions", 2*n)
        ops.memory(pred, difference, squared, distance)
    decoded = np.stack(decoded, 1).astype("uint8")
    if not np.array_equal(decoded, np.broadcast_to(factor[:, None], (n, 4))):
        raise AssertionError("prototype decoding differs from chosen factor")
    losses = np.stack(losses, 1)
    quality = np.exp(-losses)
    utility = .55*quality.mean(1) + .45*quality.prod(1)
    correct = decoded == true_factor[:, None]
    for name,count in {"utility_negations":4*n,"utility_exp":4*n,"utility_additions":4*n,
        "utility_multiplications":5*n,"utility_divisions":n,"semantic_correctness_comparisons":8*n,
        "semantic_correctness_boolean_reductions":6*n}.items():
        ops.add(name,count)
    raw = {"factor":factor.astype("uint8"),"decoded_factor":decoded,"losses":losses,"utility":utility,
           "modality_correct":correct,"all4correct":correct.all(1),"all4agree":(decoded==decoded[:,:1]).all(1)}
    raw.update({f"output_{m}":pred for m,pred in enumerate(predictions)})
    return raw


def summary(raw, mask=None):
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


def main(args):
    folder,output=Path(args.input_directory).resolve(),Path(args.output).resolve()
    if output==folder or output.is_relative_to(folder) or folder.is_relative_to(output):
        raise ValueError("output overlaps frozen input")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("output must be absent or empty")
    output.mkdir(parents=True,exist_ok=True)
    started,cpu_started=time.perf_counter(),time.process_time()
    result={"protocol":"original-input-structural-semantics-v1","complete":False,
        "source_sha256":sha(__file__),"protocol_sha256":sha(args.protocol),"config":vars(args),
        "methods":METHODS,"orders":ORDERS,"primary_order":PRIMARY,"request_counts":{"iid":512,"ood":512},
        "training_steps":0,"neural_linear_calls":0,"neural_linear_macs":0,
        "support64_is_known_analytic_dictionary":True,"old_gate_changed":False,
        "input_bindings":{"result":RESULT_SHA,"manifest":MANIFEST_SHA,"tables":TABLE_SHA},
        "evaluation":{},"quadrature_rule_setup":[]}
    try:
        if not 0<args.max_seconds<=120: raise ValueError("source bound must be <=120 seconds")
        for name,expected in (("result.json",RESULT_SHA),("artifact-manifest.json",MANIFEST_SHA),("request_tables.npz",TABLE_SHA)):
            if sha(folder/name)!=expected: raise ValueError("frozen input hash: "+name)
        prior=json.loads((folder/"result.json").read_text())
        if not prior["complete"] or prior["protocol"]!="cross-modal-intervention-v1" or prior["tables_sha256"]!=TABLE_SHA or prior["data"]!={"iid":[910611,512],"ood":[910612,512]}:
            raise ValueError("input protocol/coverage mismatch")
        bindings={v["path"]:v for v in json.loads((folder/"artifact-manifest.json").read_text())["files"]}
        for name,expected in (("result.json",RESULT_SHA),("request_tables.npz",TABLE_SHA)):
            if bindings[name]["sha256"]!=expected or (folder/name).stat().st_size!=bindings[name]["bytes"]:
                raise ValueError("input manifest mismatch")
        ops=Operations()
        def guard():
            if time.perf_counter()-started>args.max_seconds: raise TimeoutError("cooperative CPU bound reached")
        factors,tokens,clean,emitted=dictionary()
        np.savez_compressed(output/"dictionary.npz",factors=factors,tokens=tokens,
            **{f"clean_{m}":v for m,v in enumerate(clean)},
            **{f"emitted_{m}":v.astype("float32") for m,v in enumerate(emitted)})
        rules,rule_arrays={},{}
        for q in ORDERS:
            guard();tick,cpu_tick=time.perf_counter(),time.process_time()
            nodes,weights=np.polynomial.legendre.leggauss(q)
            sigma=(.45+.03)/2+((.45-.03)/2)*nodes
            if np.min(weights)<=0 or np.min(sigma)<=.03 or np.max(sigma)>=.45:
                raise ArithmeticError("invalid quadrature geometry")
            rules[q]={"nodes":nodes,"weights":weights,"sigma":sigma}
            rule_arrays.update({f"q{q}_{k}":v for k,v in rules[q].items()})
            ops.add("sigma_mapping_multiplications",q);ops.add("sigma_mapping_additions",q)
            result["quadrature_rule_setup"].append({"order":q,"cpu_seconds":time.process_time()-cpu_tick,
                "wall_seconds":time.perf_counter()-tick,"stored_array_bytes":nodes.nbytes+weights.nbytes+sigma.nbytes,
                "numpy_leggauss_calls":1,"library_dense_algebra_not_in_element_ledger":True})
        np.savez_compressed(output/"quadrature_rules.npz",**rule_arrays)
        result["numpy"]=np.__version__
        result["scope"]={
            "noise_model":"Known continuous Gaussian-scale-mixture with missing atom, evaluated at float32 observations; no quantization-cell integration.",
            "ood":"Analytic support64 is structural knowledge, not learned neural OOD generalization.",
            "compute":"No neural Linear call; nonzero search, likelihood, quadrature library algebra, memory and CPU time.",
            "ledger_exclusions":"Quadrature eigensolver internals, scalar geometry setup, dictionary construction, copying/casts, validation and summary/index bookkeeping are timed, not included in element counts.",
            "proxy_arithmetic":"float64 evaluation of float32 prototype outputs/targets; stored neural reference utility originally float32."}

        def timed(fn):
            guard()
            before=dict(ops.counts);tick,cpu_tick=time.perf_counter(),time.process_time()
            value=fn()
            guard()
            return value,{"wall_seconds":time.perf_counter()-tick,"cpu_seconds":time.process_time()-cpu_tick,
                "element_operations":{k:v-before.get(k,0) for k,v in ops.counts.items() if v!=before.get(k,0)}}

        with np.load(folder/"request_tables.npz",allow_pickle=False) as source:
            for split in ("iid","ood"):
                guard()
                inputs=[source[f"{split}_input_{m}"] for m in range(4)]
                targets=[source[f"{split}_target_{m}"] for m in range(4)]
                true=source[f"{split}_target_factor"].astype("uint8")
                n=len(true)
                if n!=512 or any(x.shape!=(n,d) or y.shape!=(n,d) for x,y,d in zip(inputs,targets,DIMS)):
                    raise AssertionError("original observation geometry")
                if not all(np.array_equal(y,clean[m][true].astype("float32")) for m,y in enumerate(targets)):
                    raise AssertionError("target/analytic dictionary mismatch")
                missing=np.stack([(x==0).all(1) for x in inputs],1)
                ops.add("missingness_zero_comparisons",n*sum(DIMS))
                ops.add("missingness_boolean_reductions",n*(sum(DIMS)-4))
                evidence={"true_factor":true,"missing":missing,"missing_count":missing.sum(1)}
                evidence.update({f"input_{m}":v for m,v in enumerate(inputs)})
                evidence.update({f"target_{m}":v for m,v in enumerate(targets)})
                report={"requests":n,"missing_per_modality":missing.sum(0).tolist(),
                    "missing_count_histogram":np.bincount(missing.sum(1),minlength=5).tolist(),
                    "methods":{},"quadrature":{},"numerical_convergence":{},"paired":{},"neural_stop_references":[]}
                rss,report["rss_execution"]=timed(lambda:rss_table(inputs,clean,ops,guard))
                evidence["rss"]=rss
                scores,report["text_score_execution"]=timed(lambda:text_scores(inputs[0],tokens,ops))
                evidence["text_scores"]=scores
                actions={}
                for support,allowed in SUPPORTS.items():
                    tick,cpu_tick=time.perf_counter(),time.process_time()
                    chosen=allowed[scores[:,allowed].argmax(1)]
                    ops.add("text_argmax_comparisons",n*(support-1))
                    if not np.all(chosen[missing[:,0]]==allowed[0]):
                        raise AssertionError("missing text tie convention")
                    actions[f"text_support{support}"]=chosen
                    evidence[f"text_support{support}__selection_factor"]=chosen
                    report[f"text_support{support}_selection_execution"]={"wall_seconds":time.perf_counter()-tick,
                        "cpu_seconds":time.process_time()-cpu_tick,"argmax_comparisons":n*(support-1)}
                posterior_values={}
                for q in ORDERS:
                    ll,execution=timed(lambda:likelihood(rss,missing,rules[q],ops,guard))
                    evidence[f"q{q}__log_likelihood"]=ll
                    report["quadrature"][str(q)]={"likelihood_execution":execution,"supports":{}}
                    for support,allowed in SUPPORTS.items():
                        (joint,probability,chosen,log_evidence),execution=timed(lambda:posterior(ll,allowed,ops))
                        if np.any(probability<0) or np.max(np.abs(probability.sum(1)-1))>1e-12:
                            raise ArithmeticError("posterior normalization")
                        if not np.all(chosen[missing.all(1)]==allowed[0]):
                            raise AssertionError("all-missing prior tie convention")
                        stem=f"q{q}_support{support}"
                        evidence[stem+"__joint_log_likelihood"]=joint
                        evidence[stem+"__posterior"]=probability
                        evidence[stem+"__factor"]=chosen.astype("uint8")
                        evidence[stem+"__log_evidence"]=log_evidence
                        posterior_values[(q,support)]=(probability,chosen)
                        report["quadrature"][str(q)]["supports"][str(support)]={"normalization_execution":execution,
                            "map_factor_accuracy":float((chosen==true).mean()),"zero_prob_true":int((probability[np.arange(n),true]==0).sum())}
                        if q==PRIMARY: actions[f"posterior_support{support}"]=chosen
                for q in (64,128):
                    ll_error=np.max(np.abs(evidence[f"q{q}__log_likelihood"]-evidence["q256__log_likelihood"]),axis=(1,2))
                    evidence[f"q{q}_vs256__maximum_loglik_difference"]=ll_error
                    for support in SUPPORTS:
                        probability,chosen=posterior_values[(q,support)]
                        baseline,reference=posterior_values[(256,support)]
                        l1=np.abs(probability-baseline).sum(1)
                        changed=chosen!=reference
                        stem=f"q{q}_vs256_support{support}"
                        evidence[stem+"__posterior_l1"]=l1
                        evidence[stem+"__map_changed"]=changed
                        report["numerical_convergence"][stem]={"maximum_absolute_loglik_difference":float(ll_error.max()),
                            "maximum_posterior_l1":float(l1.max()),"map_changed_requests":int(changed.sum()),
                            "primary_order_is_predeclared":True}

                raw_methods={}
                for method in METHODS:
                    raw,execution=timed(lambda:output_metrics(actions[method],emitted,clean,tokens,targets,true,ops))
                    raw_methods[method]=raw
                    evidence.update({method+"__"+k:v for k,v in raw.items()})
                    groups={f"missing_count_{k}":summary(raw,missing.sum(1)==k) for k in range(5)}
                    groups.update({f"text_missing_{int(k)}":summary(raw,missing[:,0]==k) for k in (False,True)})
                    report["methods"][method]={"metrics":summary(raw),"groups":groups,"output_metric_execution":execution,
                        "scope":"Shared analytic factor generates all four outputs; agreement is built into the interface."}
                for left,right in PAIRS:
                    values,stats=paired(raw_methods[left],raw_methods[right])
                    name=left+"_minus_"+right
                    evidence.update({name+"__"+k:v for k,v in values.items()})
                    report["paired"][name]=stats
                for old in prior["runs"]:
                    seed,mode,arm=old["seed"],old["mode"],old["training_arm"]
                    stem=f"{seed}_{mode}_{arm}_{split}_{arm}"
                    ids=source[stem+"_factor"][0].astype("uint8")
                    native={"utility":source[stem+"_utility"][0],"losses":source[stem+"_loss"][0],
                            "modality_correct":ids==true[:,None],"all4correct":(ids==true[:,None]).all(1),
                            "all4agree":(ids==ids[:,:1]).all(1)}
                    key=f"neural_{seed}_{mode}_{arm}"
                    evidence.update({key+"__"+k:v for k,v in native.items()})
                    evidence[key+"__decoded_factor"]=ids
                    reference={"seed":seed,"mode":mode,"training_arm":arm,"path":[],"metrics":summary(native),"paired":{}}
                    for method in METHODS:
                        values,stats=paired(raw_methods[method],native)
                        name=method+"_minus_"+key
                        evidence.update({name+"__"+k:v for k,v in values.items()})
                        reference["paired"][method]=stats
                    report["neural_stop_references"].append(reference)
                tick,cpu_tick=time.perf_counter(),time.process_time()
                p=output/f"evidence_{split}.npz"
                np.savez_compressed(p,**evidence)
                report["serialization"]={"wall_seconds":time.perf_counter()-tick,"cpu_seconds":time.process_time()-cpu_tick}
                report.update(evidence_file=p.name,evidence_bytes=p.stat().st_size,evidence_sha256=sha(p),
                    uncompressed_retained_array_bytes=sum(v.nbytes for v in evidence.values()))
                result["evaluation"][split]=report
                save(output/"result.json",result)
                guard()
        result["operations"]=ops.snapshot()
        result["complete"]=True
        result["outcome"]="completed_predeclared_structural_baselines_no_training"
    except Exception as exc:
        result["failure"]=type(exc).__name__+": "+str(exc)
        result["failure_traceback"]=traceback.format_exc()
    result["elapsed_seconds"]=time.perf_counter()-started
    result["process_cpu_seconds"]=time.process_time()-cpu_started
    result["os_peak_rss_kib"]=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    result["runtime_scope"]="ROG/Linux CPU; ru_maxrss is KiB, and includes interpreter/library residency."
    save(output/"result.json",result)
    files=[{"path":p.name,"bytes":p.stat().st_size,"sha256":sha(p)} for p in sorted(output.iterdir())
           if p.is_file() and p.name!="artifact-manifest.json"]
    save(output/"artifact-manifest.json",{"schema":"hepta-artifact-manifest-v1","request_id":args.request_id,"files":files})
    print(json.dumps({k:result.get(k) for k in ("complete","outcome","elapsed_seconds","process_cpu_seconds","failure")}))
    return 0 if result["complete"] else 4


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("input-directory","protocol","output","request-id"): parser.add_argument("--"+name,required=True)
    parser.add_argument("--max-seconds",type=float,default=120)
    raise SystemExit(main(parser.parse_args()))
