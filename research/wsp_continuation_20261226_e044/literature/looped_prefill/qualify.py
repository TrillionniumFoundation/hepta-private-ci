"""Fixed functional comparison, not model training or benchmark reproduction."""
from __future__ import annotations

import collections
import importlib.util
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
INPUT = json.loads((HERE / "INPUTS.json").read_text())


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def comparison(a, b, tolerance):
    a, b = np.asarray(a), np.asarray(b)
    assert a.shape == b.shape
    diff = np.abs(a - b)
    return {"shape": list(a.shape), "bitwise_equal": a.tobytes() == b.tobytes(),
            "max_absolute_error": float(diff.max(initial=0)),
            "relative_l2_error": float(np.linalg.norm(a-b) / max(np.linalg.norm(b), np.finfo(float).tiny)),
            "allclose": bool(np.allclose(a, b, **tolerance)),
            "all_finite": bool(np.isfinite(a).all() and np.isfinite(b).all())}


class Trace:
    def __init__(self):
        self.shapes = collections.Counter()
        self.max_elements = self.max_bytes = self.total_elements = 0
        self.fully_masked_rows = 0
        self.softmax_calls = self.layer_calls = self.layer_rows = 0
        self.forward_log = []
        self.cache_sizes = {}
        self.cache_max_bytes = self.cache_max_logical_bytes = 0

    def observe(self, item):
        shape = tuple(item["shape"])
        elements = int(np.prod(shape))
        self.shapes[shape] += 1
        self.max_elements = max(self.max_elements, elements)
        self.max_bytes = max(self.max_bytes, item["nbytes"])
        self.total_elements += elements
        self.fully_masked_rows += item.get("fully_masked_rows", 0)

    def instrument(self, module, research=False):
        old_softmax = module.softmax
        def softmax(scores):
            self.softmax_calls += 1
            self.observe({"shape": list(scores.shape), "nbytes": scores.nbytes})
            return old_softmax(scores)
        module.softmax = softmax
        if research:
            old_bounded = module.bounded_attend
            def bounded(q, k, v, causal, *, max_scores):
                return old_bounded(q, k, v, causal, max_scores=max_scores, observer=self.observe)
            module.bounded_attend = bounded
        old_layer = module.layer
        def layer(L, h, *args, **kwargs):
            self.layer_calls += 1
            self.layer_rows += len(h)
            return old_layer(L, h, *args, **kwargs)
        module.layer = layer
        old_forward = module.forward
        def forward(net, toks, p0, R, caches=None):
            result = old_forward(net, toks, p0, R, caches)
            self.forward_log.append({"p0": p0, "rows": len(toks), "loops": R,
                                     "logits": result.copy()})
            return result
        module.forward = forward
        old_add = module.Cache.add
        def add(cache, K, V):
            result = old_add(cache, K, V)
            self.cache_sizes[id(cache)] = (cache.K.nbytes + cache.V.nbytes,
                                           cache.n * (K.shape[1] + V.shape[1]) * 8)
            self.cache_max_bytes = max(self.cache_max_bytes, sum(x[0] for x in self.cache_sizes.values()))
            self.cache_max_logical_bytes = max(self.cache_max_logical_bytes, sum(x[1] for x in self.cache_sizes.values()))
            return result
        module.Cache.add = add

    def public(self):
        return {"forward_calls": len(self.forward_log),
                "forward_token_rows_sum": sum(x["rows"] for x in self.forward_log),
                "layer_calls": self.layer_calls, "layer_query_rows_sum": self.layer_rows,
                "score_tile_calls": sum(self.shapes.values()), "softmax_function_calls": self.softmax_calls,
                "score_shape_histogram": [{"shape": list(k), "calls": v} for k,v in sorted(self.shapes.items())],
                "max_score_elements": self.max_elements, "max_score_bytes": self.max_bytes,
                "total_score_elements_computed": self.total_elements,
                "fully_masked_tile_rows": self.fully_masked_rows,
                "cache_instances": len(self.cache_sizes), "peak_cache_backing_bytes": self.cache_max_bytes,
                "peak_cache_logical_bytes": self.cache_max_logical_bytes,
                "cache_bytes_scope": "Cache.K/V arrays only; excludes activations, temporaries, allocator, RSS"}


def reference(q, k, v, causal):
    rows = []
    offset = len(k) - len(q)
    for i in range(len(q)):
        end = offset+i+1 if causal else len(k)
        scores = q[i:i+1] @ k[:end].T / np.sqrt(q.shape[1])
        weights = np.exp(scores - scores.max())
        rows.append((weights / weights.sum()) @ v[:end])
    return np.concatenate(rows)


def arrays(case):
    Q,K,D,V = (case[x] for x in ("q","k","d","v"))
    if case.get("constant_counterexample"):
        return np.ones((Q,D)), np.zeros((K,D)), np.arange(K,dtype=np.float64)[:,None]
    q = ((np.arange(Q*D).reshape(Q,D) % 7)-3).astype(float)/4
    k = ((np.arange(K*D).reshape(K,D) % 11)-5).astype(float)/8
    v = ((np.arange(K*V).reshape(K,V) % 13)-6).astype(float)/4
    return q*case.get("q_scale",1), k*case.get("k_scale",1), v


def helpers(bounded):
    results=[]
    for index, case in enumerate(INPUT["helper_cases"]):
        q,k,v = arrays(case)
        expected = reference(q,k,v,case["causal"])
        official = load_module("official_helper_"+str(index), HERE / "upstream/new/weights/run.py")
        official.MAX_SCORES = case["cap"]
        t1,t2 = Trace(),Trace()
        t1.instrument(official)
        observed = official.attend(q,k,v,case["causal"])
        repaired = bounded.attend(q,k,v,case["causal"], max_scores=case["cap"],observer=t2.observe)
        c1=comparison(observed,expected,INPUT["helper_reference_tolerance"])
        c2=comparison(repaired,expected,INPUT["helper_reference_tolerance"])
        assert c1["allclose"] and c2["allclose"] and c1["all_finite"] and c2["all_finite"]
        assert t2.max_elements <= case["cap"]
        entry={"case":case,"official_vs_row_reference":c1,"research_vs_row_reference":c2,
               "official_trace":t1.public(),"research_trace":t2.public(),
               "official_exceeds_declared_scaled_score_cap":t1.max_elements>case["cap"]}
        if case.get("constant_counterexample"):
            entry["reference_output"] = expected.tolist()
            entry["official_output"] = observed.tolist()
            entry["research_output"] = repaired.tolist()
        results.append(entry)

    # Explicitly stress a masked prefix state, although ascending legal causal
    # keys normally encounter a valid first key. Subsequent masked rows are
    # exercised through attend above.
    m=np.full(2,-np.inf); mass=np.zeros(2); num=np.zeros((2,2))
    m1,l1,z1=bounded._online_update(m,mass,num,np.full((2,3),-np.inf),np.ones((3,2)))
    assert np.array_equal(m1,m) and np.array_equal(l1,mass) and np.array_equal(z1,num)
    values=np.array([[2.,3.],[-1.,5.]])
    scores=np.array([[0.,-np.inf],[0.,0.]])
    m2,l2,z2=bounded._online_update(m1,l1,z1,scores,values)
    expected=np.array([[2.,3.],[.5,4.]])
    assert np.array_equal(z2/l2[:,None],expected)
    m3,l3,z3=bounded._online_update(m2,l2,z2,np.full((2,3),-np.inf),np.ones((3,2)))
    assert np.array_equal(m2,m3) and np.array_equal(l2,l3) and np.array_equal(z2,z3)
    masked={"prefix_state_unchanged":True,"later_valid_output":expected.tolist(),
            "masked_after_valid_state_unchanged":True,"scope":"synthetic online-update state, not a claim of reachable fully masked prefix in official ascending cache"}

    q,k,v=np.ones((1,1)),np.ones((1,1)),np.ones((1,1))
    invalid=[("zero_cap",q,k,v,False,0), ("bool_cap",q,k,v,False,True),
             ("empty_keys",q,k[:0],v[:0],False,1),
             ("causal_q_gt_k",np.ones((2,1)),k,v,True,1),
             ("nonfinite",q*np.inf,k,v,False,1),
             ("float32",q.astype(np.float32),k,v,False,1)]
    rejected=[]
    for name,qa,ka,va,ca,cap in invalid:
        try:
            bounded.attend(qa,ka,va,ca,max_scores=cap)
        except ValueError as error:
            rejected.append({"case":name,"rejected":True,"message":str(error)})
        else:
            raise AssertionError(name)
    # This is a diagnostic for finite-precision cancellation, outside the
    # well-scaled allclose gate. It must not be used to select a task or model.
    q=np.zeros((1,1));k=np.zeros((3,1));v=np.array([[2.**54],[1.],[-2.**54]])
    dense=reference(q,k,v,False);online=bounded.attend(q,k,v,False,max_scores=1)
    cancellation={"real_arithmetic_value":"1/3","dense_float64":dense.tolist(),
                  "online_float64":online.tolist(),
                  "bitwise_equal":dense.tobytes()==online.tobytes(),
                  "claim":"F64 reduction error is separate from the algebraic softmax identity"}
    return {"cases":results,"masked_state_fixture":masked,"invalid_inputs":rejected,
            "cancellation_diagnostic":cancellation}


def synthetic_net(case):
    def matrix(rows,cols,phase,divisor=32):
        return ((np.arange(rows*cols).reshape(rows,cols)+phase)%7-3).astype(float)/divisor
    mask,readout=case.rsplit("_",1)
    config={"mask":mask,"position_field":False,"max_tokens":12,"readout":readout,
            "loops":{"n":"input","const":2,"lin":0,"div":1,"log2":0},
            "max_new":3 if readout=="last" else None,"end_id":None,
            "out_token":{"template":[0],"slot":0}}
    layer={"heads":[[2,2]],"Wq":matrix(4,2,1),"Wk":matrix(4,2,2),
           "Wv":matrix(4,2,3),"Wo":matrix(2,4,4),"W1":matrix(4,3,5),
           "W2":matrix(3,4,6),"b1":matrix(1,3,0)[0],"b2":matrix(1,4,1)[0]}
    return {"cfg":config,"emb":[matrix(8,4,0,16)],"layers":[layer],
            "W_out":matrix(4,3,6),"b_out":np.array([.125,0.,-.125])}


def generic_runs():
    all_results=[]
    cases=([{"kind":"released","id":x["task"]+":"+x["input"],**x}
            for x in INPUT["fixed_released_weight_tasks"]] +
           [{"kind":"synthetic","id":x} for x in INPUT["synthetic_generic_tasks"]])
    counter=0
    for case in cases:
        outcomes=[]
        # Old source has no cap. New/research each run at the actual cap and an
        # explicitly scaled cap, on the same predeclared weights and inputs.
        variants=[("old",None)]+[(v,c) for c in INPUT["runtime_score_caps"] for v in ("new","research")]
        for variant,cap in variants:
            counter+=1
            rel={"old":"upstream/old/weights/run.py","new":"upstream/new/weights/run.py",
                 "research":"hepta_copy/run.py"}[variant]
            module=load_module("generic_"+str(counter),HERE/rel)
            module.NETS=str(HERE/"upstream/new/weights/networks")
            if cap is not None: module.MAX_SCORES=cap
            trace=Trace();trace.instrument(module,research=variant=="research")
            if case["kind"]=="released":
                net=module.load(case["task"])
                toks=module.prompt(case["task"],net["cfg"]["io"],case["input"])
            else:
                net=synthetic_net(case["id"]);toks=[[0],[1],[2]]
            generated=module.generate(net,toks)
            n_prefill=len(toks) if variant=="old" and net["cfg"]["mask"]=="causal" and net["cfg"]["readout"]!="all" else 1
            aligned=np.concatenate([x["logits"] for x in trace.forward_log[n_prefill-1:]],axis=0)
            check=None
            if case["kind"]=="released":
                if case["task"]=="parity":
                    answer=module.answer("parity",net["cfg"]["io"],generated)
                    truth=module.truth("parity",toks,net["cfg"]["io"])
                    check={"answer":answer,"reference":truth,"correct":answer==truth}
                    assert check["correct"]
                else:
                    valid,goal,moves,best=module.check(case["task"],int(case["input"]),net["cfg"]["io"],generated)
                    check={"valid":valid,"goal":goal,"moves":moves,"optimal_moves":best}
                    assert valid and goal and moves==best
            if variant=="research": assert trace.max_elements <= cap
            outcomes.append({"variant":variant,"score_cap_override":cap,"generated_ids":generated,
                             "trace":trace.public(),"task_check":check,"aligned_logits":aligned})
        baseline=outcomes[0]
        baseline_logits=baseline["aligned_logits"].copy()
        for outcome in outcomes:
            assert outcome["generated_ids"]==baseline["generated_ids"]
            c=comparison(outcome.pop("aligned_logits"),baseline_logits,INPUT["official_logit_tolerance"])
            outcome["logits_vs_old"]=c
            assert c["all_finite"] and c["allclose"]
        all_results.append({"case":case,"runs":outcomes,"all_generated_ids_equal":True})
    return all_results


def audit_task_domains():
    summaries=[]
    for file in sorted((HERE/"upstream/new/weights/networks").glob("*.json")):
        if file.name.endswith(".fetch.json"):
            continue
        c=json.loads(file.read_text())
        summaries.append({"name":c["name"],"max_tokens":c["max_tokens"],
                          "mask":c["mask"],"position_field":c["position_field"],
                          "max_new":c["max_new"],"context_gt_default_score_cap":c["max_tokens"]>2**20})
    h=json.loads((HERE/"upstream/new/weights/networks/hanoi.json").read_text())
    ns=[int(x[2:]) for x in h["io"]["vocab"] if isinstance(x,str) and x.startswith("N=")]
    assert ns==list(range(1,21)) and h["max_tokens"]==2**21 and h["position_field"] is False
    module=load_module("official_domain_only",HERE/"upstream/new/weights/run.py")
    prompt20=module.prompt("hanoi",h["io"],"20")
    with np.load(HERE/"upstream/new/weights/networks/hanoi.npz",allow_pickle=False) as archive:
        token_embedding_shape=[int(x) for x in archive["emb.tok.shape"]]
    assert len(prompt20)==42 and max(x[0] for x in prompt20)<token_embedding_shape[0]
    return {"all_ten_configs":summaries,"hanoi":{
        "allowed_N_tokens":ns,"N20_prompt_tokens":42,"optimal_N20_move_count":2**20-1,
        "actual_token_embedding_shape":token_embedding_shape,"N20_largest_token_id":max(x[0] for x in prompt20),
        "K_after_all_N20_moves_if_correctly_generated":42+2**20-1,
        "score_bytes_at_that_decode_step":8*(42+2**20-1),
        "bytes_over_eight_MiB":8*41,
        "reason":"No positional embedding in hanoi; generate only bounds context at 2^21. The normal prompt has 42 tokens; crossing 2^20 keys is a conditional late-decoding property, not a long-prompt test.",
        "million_move_run_executed":False,"observed_real_task_OOM":False}}


def run():
    bounded=load_module("bounded_attention",HERE/"hepta_copy/bounded_attention.py")
    return {"schema":"hepta.looped-prefill-functional-results.v1",
            "status":"PASS","scope":"fixed program/weights functional and numerical qualification only",
            "helpers":helpers(bounded),"generic_runs":generic_runs(),"task_domains":audit_task_domains(),
            "training_runs":0,"gradients":0,"Hepta_Actor_calls":0,"native_runtime_calls":0,
            "production_changes":0,"new_model_capability_claimed":False}
