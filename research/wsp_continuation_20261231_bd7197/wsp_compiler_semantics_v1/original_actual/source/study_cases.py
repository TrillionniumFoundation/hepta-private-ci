"""Frozen finite compiler semantics study. Definitions only until run()."""
from __future__ import annotations
import copy
import hashlib
import json
import math
import struct

EXECUTION_ID = "wsp-compiler-semantics-bd719729-v1"
DELTA = 2.0**-32
TINY = 2.0**-42
DTYPE_NAMES = ("float32", "float64")
COUNTS = None
T = None
N = None

def need(ok, code):
    if not ok:
        raise AssertionError(code)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def positive_part(obs):
    return {0: max(obs[0], 0.0)}

def tiny_floor(obs):
    return {0: max(obs[0], 1.0/4398046511104.0)}

def branch_gt(obs):
    if obs[0] > 0.0:
        return {0: 1.0}
    return {}

def branch_ge(obs):
    if obs[0] >= 0.0:
        return {0: 1.0}
    return {}

def dtype_of(name):
    return T.float32 if name == "float32" else T.float64

def cast(value, name):
    return struct.unpack("<f" if name == "float32" else "<d",
        struct.pack("<f" if name == "float32" else "<d", value))[0]

def tensor_record(tensor):
    a = tensor.detach().cpu().contiguous().numpy()
    raw = a.tobytes(order="C")
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "raw_hex": raw.hex(), "bytes": len(raw), "sha256": sha(raw)}

def parameters(model):
    rows = {k: tensor_record(v) for k, v in model.state_dict().items()}
    encoded = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    return {"tensors": rows, "snapshot_sha256": sha(encoded),
            "scalar_parameters": sum(v.numel() for v in model.parameters())}

def compile_model(tag, build, emit, due):
    due()
    COUNTS["compile_attempts"] += 1
    before = tensor_record(T.get_rng_state())
    model = build()
    after = tensor_record(T.get_rng_state())
    COUNTS["compile_returns"] += 1
    COUNTS["rng_state_observations"] += 2
    changed = before["raw_hex"] != after["raw_hex"]
    COUNTS["compiles_with_changed_torch_rng_state"] += int(changed)
    emit({"record_kind": "COMPILE", "id": tag,
          "constructor_rng_before": before, "constructor_rng_after": after,
          "constructor_rng_state_changed": changed, "state": parameters(model),
          "gradients_computed": False})
    return model

def forward(tag, model, values, dtype_name, emit, due):
    due()
    inputs = T.tensor(values, dtype=dtype_of(dtype_name))
    COUNTS["torch_forward_attempts"] += 1
    with T.inference_mode():
        output = model(inputs)
    COUNTS["torch_forward_returns"] += 1
    COUNTS["torch_input_rows"] += len(values)
    need(output.shape == (len(values), 1) and bool(T.isfinite(output).all()),
         "FINITE_SCALAR_FORWARD")
    emit({"record_kind": "TORCH_FORWARD", "id": tag,
          "inputs": tensor_record(inputs), "outputs": tensor_record(output),
          "state": parameters(model), "dtype_name": dtype_name})
    return [float(x) for x in output[:, 0].tolist()]

def compiler_expression(backend, dtype_name, operation):
    m = backend.MLPCompiler(2 if operation.startswith("gate") else 1, 1)
    x = m.input_var(0)
    if operation == "cse":
        out = m.relu(x) - m.relu(x + DELTA)
    elif operation == "tiny":
        out = TINY * x
    elif operation in ("gate50", "gate64"):
        out = m.gate(x, m.input_var(1), M=50.0 if operation == "gate50" else 64.0)
    else:
        raise ValueError("UNDECLARED_EXPRESSION")
    m.set_output(0, out)
    return m.compile(dtype=dtype_of(dtype_name))

def ndarray_record(array):
    a = N.ascontiguousarray(array)
    raw = a.tobytes(order="C")
    return {"shape": list(a.shape), "dtype": a.dtype.str,
            "raw_hex": raw.hex(), "bytes": len(raw), "sha256": sha(raw)}

def layers_record(layers):
    return [{"weight": ndarray_record(w), "bias": ndarray_record(b), "activation": act}
            for w, b, act in layers]

def layers_digest(layers):
    return sha(json.dumps(layers_record(layers), sort_keys=True,
                          separators=(",", ":")).encode())

def numpy_forward(tag, layers, values, emit, due):
    due()
    COUNTS["numpy_forward_attempts"] += 1
    original = N.asarray(values, dtype=N.float64)
    out = original
    for w, b, act in layers:
        out = out @ w + b
        if act == "relu":
            out = N.maximum(out, 0.0)
        else:
            need(act == "linear", "DECLARED_RELU_ONLY_FORWARD")
    COUNTS["numpy_forward_returns"] += 1
    COUNTS["numpy_input_rows"] += len(values)
    need(out.shape == (len(values), 1) and bool(N.isfinite(out).all()),
         "FINITE_NUMPY_FORWARD")
    emit({"record_kind": "NUMPY_FORWARD", "id": tag,
          "layers": layers_record(layers), "inputs": ndarray_record(original),
          "outputs": ndarray_record(out)})
    return out

def layer(w, b, act):
    return (N.asarray(w, dtype=N.float64), N.asarray(b, dtype=N.float64), act)

def run(modules, emit, due):
    global T, N, COUNTS
    import torch
    import numpy
    T, N = torch, numpy
    COUNTS = {"compile_attempts": 0, "compile_returns": 0,
        "rng_state_observations": 0, "compiles_with_changed_torch_rng_state": 0,
        "model_deepcopies": 0, "torch_forward_attempts": 0,
        "torch_forward_returns": 0, "torch_input_rows": 0,
        "typed_parameter_word_changes": 0, "full_model_restores": 0,
        "splice_attempts": 0, "splice_returns": 0,
        "guard_attempts": 0, "guard_returns": 0, "guard_rejections": 0,
        "numpy_forward_attempts": 0, "numpy_forward_returns": 0,
        "numpy_input_rows": 0, "gradient_calls": 0, "optimizer_steps": 0,
        "training_batches": 0, "checkpoint_model_calls": 0,
        "production_adoptions": 0}
    ob, sb = modules["backend_original"], modules["backend_strict"]
    op, sp = modules["python_original"], modules["python_strict"]
    guard = modules["strict_contract"].guarded_splice
    outcomes = []
    near = [-2*DELTA, -DELTA, -DELTA/2, 0.0, DELTA/2, DELTA, 2*DELTA]
    cse_x = near + [1.0]
    tiny_x = [-2.0, -1.0, -.5, 0.0, .5, 1.0, 2.0]
    branch_x = [-1/16, -1/64, -DELTA, 0.0, DELTA, 1/64, 1/16]
    relu_x = [-60.0, -2.0, -.5, 0.0, .5, 2.0, 60.0]
    gate_x = [[flag, value] for flag in (0.0, 1.0)
              for value in (-60.0, -50.0, -1.0, 0.0, 1.0, 50.0, 60.0)]
    for dtype_name in DTYPE_NAMES:
        for method, backend in (("original", ob), ("strict", sb)):
            tag = "cse/"+method+"/"+dtype_name
            model = compile_model(tag, lambda b=backend,d=dtype_name:
                compiler_expression(b, d, "cse"), emit, due)
            y = forward(tag, model, [[x] for x in cse_x], dtype_name, emit, due)
            real = [max(x, 0.0)-max(x+DELTA, 0.0) for x in cse_x]
            target = [cast(max(cast(x,dtype_name),0.0)-max(
                cast(cast(x,dtype_name)+cast(DELTA,dtype_name),dtype_name),0.0),dtype_name)
                for x in cse_x]
            if method == "original":
                need(y == [0.0]*len(cse_x) and y[3] != target[3], "CSE_ALIAS_COUNTEREXAMPLE")
            else:
                need(y == target and y[:7] == real[:7], "STRICT_CSE_FIXED_PANEL")
                if dtype_name == "float32":
                    need(y[-1] == 0.0 and real[-1] == -DELTA,
                         "PRESERVED_REAL_VS_F32_CANCELLATION_LIMITATION")
                else:
                    need(y == real, "F64_DYADIC_PANEL")
            row = {"id":tag,"kind":"CSE","observed":y,"real_dyadic_reference":real,
                   "target_sequence_reference":target,
                   "target_mismatches":sum(a!=b for a,b in zip(y,target)),
                   "real_mismatches":sum(a!=b for a,b in zip(y,real))}
            emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
        for method, backend in (("original", ob), ("strict", sb)):
            tag = "tiny/"+method+"/"+dtype_name
            model = compile_model(tag, lambda b=backend,d=dtype_name:
                compiler_expression(b,d,"tiny"), emit, due)
            y = forward(tag, model, [[x] for x in tiny_x], dtype_name, emit, due)
            truth = [TINY*x for x in tiny_x]
            need(y == ([0.0]*len(tiny_x) if method=="original" else truth),
                 "TINY_COEFFICIENT_DECLARED_OUTCOME")
            row={"id":tag,"kind":"TINY_COEFFICIENT","observed":y,"reference":truth,
                 "mismatches":sum(a!=b for a,b in zip(y,truth))}
            emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
        branch_outputs = {}
        for relation, fn in (("gt",branch_gt),("ge",branch_ge)):
            tag="branch/"+relation+"/"+dtype_name
            model=compile_model(tag,lambda f=fn,d=dtype_name:
                op.compile_python_mlp(f,1,1,sharpness=40.0,dtype=dtype_of(d)),emit,due)
            y=forward(tag,model,[[x] for x in branch_x],dtype_name,emit,due)
            truth=[float(fn([x]).get(0,0.0)) for x in branch_x]
            accepted=[i for i,x in enumerate(branch_x) if abs(40.0*x)>=0.5]
            rejected=[i for i,x in enumerate(branch_x) if abs(40.0*x)<0.5]
            need(accepted==[0,1,5,6] and rejected==[2,3,4],"FROZEN_MARGIN_PARTITION")
            need(all(y[i]==truth[i] for i in accepted),"MARGIN_DOMAIN_BRANCH_MATCH")
            need(y[4]!=truth[4],"NEAR_POSITIVE_BRANCH_COUNTEREXAMPLE")
            if relation=="ge":need(y[3]!=truth[3],"THRESHOLD_GE_COUNTEREXAMPLE")
            branch_outputs[relation]=y
            row={"id":tag,"kind":"BRANCH_DOMAIN","observed":y,"python_reference":truth,
                 "margin_accepted_indices":accepted,"margin_rejected_indices":rejected,
                 "mismatches":sum(a!=b for a,b in zip(y,truth))}
            emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
        need(branch_outputs["gt"]==branch_outputs["ge"],"ORIGINAL_GT_GE_IDENTICAL_LOWERING")
        for method, frontend in (("original",op),("strict",sp)):
            tag="relu_control/"+method+"/"+dtype_name
            model=compile_model(tag,lambda f=frontend,d=dtype_name:
                f.compile_python_mlp(positive_part,1,1,dtype=dtype_of(d)),emit,due)
            y=forward(tag,model,[[x] for x in relu_x],dtype_name,emit,due)
            need(y==[max(x,0.0) for x in relu_x],"POSITIVE_RELU_CONTROL")
            row={"id":tag,"kind":"POSITIVE_CONTROL","observed":y,"all_match":True}
            emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
        for method, frontend in (("original",op),("strict",sp)):
            tag="tiny_floor/"+method+"/"+dtype_name
            model=compile_model(tag,lambda f=frontend,d=dtype_name:
                f.compile_python_mlp(tiny_floor,1,1,dtype=dtype_of(d)),emit,due)
            inputs=[x*TINY for x in tiny_x]
            y=forward(tag,model,[[x] for x in inputs],dtype_name,emit,due)
            truth=[max(x,TINY) for x in inputs]
            expected_floor=[max(x,0.0) for x in inputs] if method=="original" else truth
            need(y==expected_floor,"TINY_NONZERO_MAX_CONSTANT")
            row={"id":tag,"kind":"TINY_MAX_FLOOR","observed":y,"reference":truth,
                 "mismatches":sum(a!=b for a,b in zip(y,truth))}
            emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
        tag="gate50/"+dtype_name
        original=compile_model(tag,lambda d=dtype_name:compiler_expression(ob,d,"gate50"),emit,due)
        reference=compile_model("gate64_reference/"+dtype_name,
            lambda d=dtype_name:compiler_expression(ob,d,"gate64"),emit,due)
        before=parameters(original)
        y0=forward(tag,original,gate_x,dtype_name,emit,due)
        yr=forward("gate64_reference/"+dtype_name,reference,gate_x,dtype_name,emit,due)
        edited=copy.deepcopy(original);COUNTS["model_deepcopies"]+=1
        need(len(edited)==3 and isinstance(edited[0],T.nn.Linear)
             and isinstance(edited[1],T.nn.ReLU) and isinstance(edited[2],T.nn.Linear),
             "FIXED_GATE_ARCHITECTURE")
        need(edited[0].weight.tolist()==[[50.0,1.0],[50.0,-1.0]]
             and edited[0].bias.tolist()==[-50.0,-50.0]
             and edited[2].weight.tolist()==[[1.0,-1.0]]
             and edited[2].bias.tolist()==[0.0],"FIXED_GATE_ORIGINAL_PARAMETERS")
        saved={k:v.detach().clone() for k,v in edited.state_dict().items()}
        with T.no_grad():
            edited[0].weight[:,0]=64.0
            edited[0].bias[:]=-64.0
        changed=sum(int((v!=saved[k]).sum().item()) for k,v in edited.state_dict().items())
        need(changed==4,"EXACT_FOUR_PARAMETER_WORD_EDIT")
        COUNTS["typed_parameter_word_changes"]+=changed
        need(parameters(edited)==parameters(reference),"EDIT_EQUALS_INDEPENDENT_M64_COMPILATION")
        ye=forward("gate64_edited/"+dtype_name,edited,gate_x,dtype_name,emit,due)
        truth=[flag*value for flag,value in gate_x]
        need(yr==ye==truth,"EDITED_GATE_FULL_FROZEN_PANEL")
        inside=[i for i,(_,v) in enumerate(gate_x) if abs(v)<=50]
        need(all(y0[i]==truth[i] for i in inside),"ORIGINAL_GATE_DOCUMENTED_DOMAIN")
        need(y0[0]==-10.0 and y0[6]==10.0,"CALLER_OUTSIDE_M50_DOMAIN")
        edited.load_state_dict(saved,strict=True);COUNTS["full_model_restores"]+=1
        need(parameters(edited)==before and parameters(original)==before,"COMPLETE_PARAMETERS_RESTORED")
        restored=forward("gate50_restored/"+dtype_name,edited,gate_x,dtype_name,emit,due)
        need(restored==y0,"RESTORED_GATE_FORWARD_EQUAL")
        row={"id":"gate_edit/"+dtype_name,"kind":"DECLARED_DOMAIN_EXPANSION",
             "original":y0,"edited":ye,"reference":yr,"restored":restored,
             "changed_parameter_words":changed,"original_formula_inside_declared_domain_matches":True,
             "original_M":50,"new_M":64,"original_state_unchanged":True,
             "edited_instance_restored":True,"backpropagation":False}
        emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
    grid=[[-3.0],[-2.0],[-1.0],[0.0],[1.0],[2.0],[3.0]]
    zero_patch=[layer([[0]],[0],"relu"),layer([[0]],[0],"linear")]
    nonzero_patch=[layer([[1]],[-2],"relu"),layer([[1]],[0],"linear")]
    cases=[("unsafe_min_norm",[layer([[2,1]],[0,0],"relu"),
             layer([[2],[1]],[0],"linear")],zero_patch,False),
           ("unsafe_cross_connection",[layer([[1,2]],[0,0],"relu"),
             layer([[1,3],[4,5]],[0,0],"relu"),layer([[1],[0]],[0],"linear")],zero_patch,False),
           ("isolated_two_layer",[layer([[1,2,0,0]],[0,0,0,0],"relu"),
             layer([[1],[2],[0],[0]],[0],"linear")],nonzero_patch,True),
           ("isolated_padded_depth",[layer([[1,0]],[0,0],"relu"),
             layer([[2,0],[0,0]],[0,0],"relu"),layer([[3],[0]],[0],"linear")],nonzero_patch,True)]
    def counted_splice(base,patch,**kwargs):
        COUNTS["splice_attempts"]+=1
        value=op.splice(base,patch,**kwargs)
        COUNTS["splice_returns"]+=1
        return value
    for name,base,patch,allow in cases:
        due();old_digest=layers_digest(base);patch_digest=layers_digest(patch)
        COUNTS["guard_attempts"]+=1
        if allow:
            new,report=guard(base,patch,splice_fn=counted_splice)
            COUNTS["guard_returns"]+=1
            guard_result="ACCEPTED_ISOLATED_LANES"
        else:
            try:
                guard(base,patch,splice_fn=counted_splice)
            except ValueError as exc:
                COUNTS["guard_rejections"]+=1;guard_result="REJECTED: "+str(exc)
            else:
                raise AssertionError("UNSAFE_LANES_MUST_BE_REJECTED")
            new,report=counted_splice(base,patch,select="min_norm" if name=="unsafe_min_norm" else "tail")
        need(layers_digest(base)==old_digest and layers_digest(patch)==patch_digest,
             "SPLICE_OR_GUARD_MUST_NOT_MUTATE_INPUT_ARRAYS")
        yb=numpy_forward(name+"/base",base,grid,emit,due)
        yp=numpy_forward(name+"/patch",patch,grid,emit,due)
        yn=numpy_forward(name+"/spliced",new,grid,emit,due)
        equal=bool(N.array_equal(yn,yb+yp))
        need(equal==allow,"FROZEN_SPLICE_CONTROL_OR_COUNTEREXAMPLE")
        row={"id":name,"kind":"SPLICE_ISOLATION","guard_result":guard_result,
             "author_report":report,"input_arrays_unchanged":True,
             "spliced_equals_base_plus_patch_on_panel":equal,
             "difference_from_sum":ndarray_record(yn-yb-yp),
             "zero_patch":not allow,"real_arithmetic_condition_not_universal_F32_claim":True}
        emit(dict(record_kind="ASSESSMENT",**row));outcomes.append(row)
    expected={"compile_attempts":24,"compile_returns":24,"rng_state_observations":48,
        "model_deepcopies":2,"torch_forward_attempts":28,"torch_forward_returns":28,
        "torch_input_rows":256,"typed_parameter_word_changes":8,"full_model_restores":2,
        "splice_attempts":4,"splice_returns":4,"guard_attempts":4,"guard_returns":2,
        "guard_rejections":2,"numpy_forward_attempts":12,"numpy_forward_returns":12,
        "numpy_input_rows":84,"gradient_calls":0,"optimizer_steps":0,
        "training_batches":0,"checkpoint_model_calls":0,"production_adoptions":0}
    need(all(COUNTS[k]==v for k,v in expected.items()),"DECLARED_FINITE_OPERATION_COUNTS")
    need(COUNTS["compiles_with_changed_torch_rng_state"]==24,"AUTHOR_LINEAR_CONSTRUCTORS_CONSUME_RNG")
    return {"schema":"hepta.wsp-compiler.finite-result.v1","execution_id":EXECUTION_ID,
            "study_completed":True,"counts":dict(COUNTS),"assessments":outcomes,
            "full_author_benchmark_reproduced":False,"actual_checkpoint_quality_claimed":False,
            "no_gradient_weight_edit_gate_word_count_F32":4,
            "no_gradient_weight_edit_gate_word_count_F64":4,
            "global_F32_semantic_equivalence_claimed":False,
            "all_runtime_entropy_claimed_zero":False}
