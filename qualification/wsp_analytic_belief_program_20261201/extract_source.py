"""Recover the causal analytic input and prove a fixed-H protection obstruction."""
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

import numpy as np
from scipy.linalg import qr


def bareiss(matrix):
    a = [list(row) for row in matrix]
    sign, previous, n = 1, 1, len(a)
    for k in range(n-1):
        if not a[k][k]:
            swap = next((j for j in range(k+1,n) if a[j][k]),None)
            if swap is None:
                return 0
            a[k],a[swap] = a[swap],a[k]
            sign = -sign
        pivot = a[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                numerator = a[i][j]*pivot-a[i][k]*a[k][j]
                assert numerator % previous == 0
                a[i][j] = numerator//previous
            a[i][k] = 0
        previous = pivot
    return sign*a[-1][-1]


def run(original,candidates,confirmation,output):
    output.mkdir(exist_ok=False)
    start = time.process_time()
    reference = original/"authenticated_v1/044/outer/source/reference"
    semantic = original/"authenticated_v1/044/outer/source/semantic"
    sys.path.insert(0,str(reference))
    import data_contract as dc
    import own_context
    import value_graph as vg
    source_pins = {name:dc.pin(semantic/(name+".py")) for name in
                  ("checked_replay","legacy_task","joint_task","joint_deploy","run_head_edit","planning")}
    ctx = own_context.load(source_pins)
    model_raw = (candidates/"KEEP.MODEL.json.gz").read_bytes()
    model = json.loads(gzip.decompress(model_raw))
    policy = ctx.NumpyPolicy(model)
    assert model["family"] == "renewal" and model["public_dimensions"] == 43
    assert policy.n_grid+2 == 33 and model["head_dimensions"] == [85,48,4]
    observations = [json.loads(line) for line in (confirmation/"OBSERVATIONS.jsonl").read_text().splitlines()]
    H_all,prob_all,logit_all,contexts,rows,oracle_all = [],[],[],[],[],[]
    max_hidden_error,max_source_error,physical_keys = 0.,0.,0
    binary = bytearray(b"HBELIF01")
    binary.extend(struct.pack('<II',33,len(observations)))
    binary.extend(bytes(int(x>0) for x in model["coordinates"]))
    binary.extend(np.asarray(model["confusion"],dtype='<f8').tobytes())
    for obs in observations:
        ordinal = obs["ordinal"]
        folder = confirmation/f"world_{ordinal:03}"
        graph_raw = gzip.decompress((folder/"graph.private.json.gz").read_bytes())
        assert hashlib.sha256(graph_raw).hexdigest() == obs["graph_sha256"]
        graph = json.loads(graph_raw)
        with np.load(folder/"arrays.private.npz",allow_pickle=False) as data:
            original_hidden = data["hidden"].copy()
            keep_scores = data["KEEP_scores"].copy()
            keep_logits = data["KEEP_logits"].copy()
        public = graph["public"]
        x,cache = vg.semantic_inputs(ctx,public,policy,graph["states"],lambda:None)
        regenerated = vg.strict_hidden(model,x)
        assert regenerated.tobytes() == original_hidden.tobytes()
        p = x[:,83]
        assert np.isfinite(p).all() and np.all((p>=0)&(p<=1))
        oracle_all.append(np.asarray(graph["posterior"]))
        source_error = np.max(np.abs(p-oracle_all[-1]))
        max_source_error = max(max_source_error,float(source_error))
        key_map,keys,state_key = {},[],[]
        for state in graph["states"]:
            key = (state["tick"],tuple((r["observation_tick"],r["observation"]) for r in state["history"]))
            if key not in key_map:
                key_map[key] = len(keys);keys.append(key)
            state_key.append(key_map[key])
        physical_keys += len(keys)
        prior = ctx.deploy["prior_mass"](policy.n_grid,public["prior_distance"])
        binary.extend(np.asarray(prior,dtype='<f8').tobytes())
        for duration,drive in zip(public["duration"],public["drive"]):
            binary.extend(np.asarray(policy.tables[(duration,drive)],dtype='<f8').tobytes())
        binary.extend(np.asarray(public["reliability"],dtype='<f8').tobytes())
        binary.extend(struct.pack('<II',len(keys),len(graph["states"])))
        for tick,history in keys:
            assert len(history)<=3
            binary.extend(struct.pack('<BB',tick,len(history)))
            for boundary,symbol in history:
                binary.extend(struct.pack('<BB',boundary,symbol))
        for key,scores in zip(state_key,keep_scores):
            binary.extend(struct.pack('<I',key));binary.extend(np.asarray(scores,dtype='<f8').tobytes())
        np.savez_compressed(output/f"world_{ordinal:03}.source.private.npz",inputs=x,probability=p,state_key=state_key)
        rows.append({"world":ordinal,"states":len(x),"physical_keys":len(keys),"source_probability_max_error":float(source_error),
            "hidden_bitwise_match":True,"input_sha256":hashlib.sha256(x.tobytes()).hexdigest()})
        H_all.append(original_hidden);prob_all.append(p.copy());logit_all.append(keep_logits[:,3].copy())
        contexts += [(ordinal,i) for i in range(len(x))]
        if (ordinal+1)%16 == 0:
            print(json.dumps({"source_worlds":ordinal+1,"cpu":time.process_time()-start}),flush=True)
    (output/"NATIVE_INPUT.private.bin").write_bytes(binary)
    H=np.concatenate(H_all);p=np.concatenate(prob_all);logits=np.concatenate(logit_all)
    guard=2.**-20
    protected=np.flatnonzero((np.sign(p-.5)==np.sign(logits))&(np.abs(p-.5)>guard)&(np.abs(logits)>guard))
    wrong=np.flatnonzero((np.sign(p-.5)!=np.sign(logits))&(np.abs(p-.5)>guard)&(np.abs(logits)>guard))
    assert len(protected)>=49 and len(wrong)>0
    _,_,pivots=qr(H[protected].T,mode='economic',pivoting=True)
    selected=protected[pivots[:49]]
    scaled=[];scales=[]
    for row in H[selected]:
        words=[F(float(x)) for x in row]
        denominator=max(x.denominator for x in words)
        scaled.append([x.numerator*(denominator//x.denominator) for x in words]);scales.append(denominator)
    determinant=bareiss(scaled)
    assert determinant != 0
    old_b=np.r_[np.asarray(model["network"]["w2"])[3],np.asarray(model["network"]["b2"])[3]]
    exact_logits=[sum((F(float(w))*F(float(h)) for w,h in zip(old_b,H[i])),F(0)) for i in selected]
    assert all((v>0)==(p[i]>.5) for v,i in zip(exact_logits,selected))
    bad=int(wrong[0]);bad_logit=sum((F(float(w))*F(float(h)) for w,h in zip(old_b,H[bad])),F(0))
    assert bad_logit != 0 and (bad_logit>0)!=(p[bad]>.5)
    np.savez_compressed(output/"PROTECTION_WITNESS.private.npz",protected_hidden=H[selected],protected_probability=p[selected],
        protected_contexts=np.asarray(contexts)[selected],old_B49=old_b,wrong_hidden=H[bad],wrong_probability=p[bad],wrong_context=contexts[bad])
    proof={"rank":49,"row_scaling_denominators":[str(x) for x in scales],"scaled_determinant":str(determinant),
        "wrong_exact_logit":{"numerator":str(bad_logit.numerator),"denominator":str(bad_logit.denominator)},
        "protected_rows":49,"protected_pool_size":len(protected),"wrong_pool_size":len(wrong),
        "conclusion":"exact confidence-preserving SIGN cannot be implemented by any B49 edit with fixed H49, even without a norm bound"}
    (output/"PROTECTION_CERTIFICATE.private.json").write_text(json.dumps(proof,indent=2)+'\n')
    head_program={"schema":"hepta-analytic-probability-head-v1","original_head_semantics":"raw3 continuation plus sigmoid logit",
        "new_head_semantics":"original raw3 continuation plus two direct terminal values",
        "source_feature":83,"source_feature_semantics":"own-law deadline strict-positive bank probability",
        "terminal_affine_weights":[[-2.,1.],[2.,-1.]],"terminal_input":["source_probability","constant_one"],
        "Q147_unchanged":True,"original_body_unchanged":True,"original_B49_preserved_but_terminal_path_bypassed":True,
        "architecture_and_edit_domain_changed":True}
    checkpoint={"schema":"joint-policy-with-analytic-program-v1","base_model":model,"head_program":head_program}
    raw=(dc.canonical(checkpoint)+'\n').encode();packed=gzip.compress(raw,mtime=0)
    (output/"PROBABILITY_PROGRAM.MODEL.json.gz").write_bytes(packed)
    assert json.loads(gzip.decompress(packed))["base_model"]==model
    result={"status":"SOURCE_AND_PROTECTION_COMPLETE","worlds":len(rows),"states":len(H),"physical_keys":physical_keys,
        "regenerated_hidden_bitwise_match":True,"source_probability_max_error_vs_retained_oracle":max_source_error,
        "source_posterior_strict_sign_mismatches":int(np.sum(np.sign(p-.5)!=np.sign(np.concatenate(oracle_all)-.5))),
        "protected_rank":49,"protected_pool_size":len(protected),"wrong_sign_pool_size":len(wrong),
        "new_model_scope":head_program,"model_program_gzip_sha256":hashlib.sha256(packed).hexdigest(),
        "native_input_sha256":hashlib.sha256(binary).hexdigest(),"native_input_bytes":len(binary),
        "work":vg.WORK,"self_cpu_seconds":time.process_time()-start,"new_random_worlds":0,"new_training":0}
    (output/"SOURCE_ROWS.private.json").write_text(json.dumps(rows,indent=2)+'\n')
    (output/"SOURCE_RESULT.json").write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result),flush=True)


if __name__=='__main__':
    run(*(Path(x) for x in sys.argv[1:]))
