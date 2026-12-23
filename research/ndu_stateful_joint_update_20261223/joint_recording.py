"""Source-only complete binary retention and mixed-precision gradient checks."""
import hashlib,json,math,struct,sys
from collections.abc import Mapping
import torch
from neural_media_model import SHAPES
from stateful_phase_media import BODY_SHAPES,checked
BODY24=("bias_0","U_1","bias_1")
MAX_FILE=4194304
def need(ok,why):
    if not ok:raise ValueError(why)
def raw_words(tensor):
    need(isinstance(tensor,torch.Tensor) and tensor.device.type=="cpu"
         and tensor.dtype in (torch.float32,torch.float64),"F32/F64 CPU words")
    need(sys.byteorder=="little","This explicit binary profile is little-endian")
    return tensor.detach().contiguous().reshape(-1).numpy().tobytes(order="C")
def put_json(store,name,value):
    raw=(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(raw)<=MAX_FILE,"JSON file cap")
    store.write(name,raw)
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def save_bundle(store,name,named):
    rows=[];parts=[];offset=0;seen=set()
    for key,value in named:
        need(type(key)is str and key not in seen,"Unique array name");seen.add(key)
        raw=raw_words(value)
        rows.append({"name":key,"shape":list(value.shape),
          "dtype":"<f4" if value.dtype==torch.float32 else "<f8","offset":offset,
          "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
          "all_finite":bool(torch.isfinite(value).all())})
        parts.append(raw);offset+=len(raw)
    need(offset<=MAX_FILE,"Complete binary file cap; no truncation")
    raw=b"".join(parts)
    store.write(name+".words",raw)
    return put_json(store,name+".layout.json",{"schema":"stateful-joint-binary-arrays-v1",
       "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"arrays":rows})

def full_parameters(model,body,projection):
    return (tuple(("base."+n,model.base.weights[n]) for n,_ in SHAPES)
       +tuple(("phase."+n,body[n]) for n in BODY_SHAPES)
       +(("projection.weight",projection.weight),("projection.bias",projection.bias)))

def validate_initial(model,body,projection,original_parts):
    need(isinstance(original_parts,Mapping),"Source-admitted original parameter words")
    expected={"base."+n for n,_ in SHAPES}|{"phase."+n for n in BODY24}
    need(set(original_parts)==expected and all(type(x)is bytes for x in original_parts.values()),
         "All original base16 and phase24 words")
    original=b"".join(original_parts["base."+n] for n,_ in SHAPES)\
        +b"".join(original_parts["phase."+n] for n in BODY24)
    need(len(original)==3308588 and hashlib.sha256(original).hexdigest()==\
         "90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654",
         "Exact complete previously fixed head8 checkpoint")
    model._base();model._body(body);projection.check()
    for n,_ in SHAPES:
        need(raw_words(model.base.weights[n])==original_parts["base."+n],"Original head8 base words")
    for n in BODY24:
        old=original_parts["phase."+n]
        need(len(old)==math.prod(BODY_SHAPES[n])*4,"Original phase block length")
        lifted=b"".join(struct.pack("<d",x[0]) for x in struct.iter_unpack("<f",old))
        need(raw_words(body[n])==lifted,"Exact original F32-to-F64 body lift")
    need(raw_words(body["U_0"])==struct.pack("<4d",*(1/16,)*4),"Fixed nonzero input coupling")
    need(raw_words(projection.weight)==bytes(44*8) and raw_words(projection.bias)==bytes(8),
         "Explicit positive-zero initial projection")
    active=model.named_optimizer_tensors(body,projection)
    need(len(active)==18 and sum(p.numel() for _,p in active)==825228,"Complete active parameter count")
    need(all(p.is_leaf and p.requires_grad for _,p in active),"Explicit optimizer leaf tensors")
    need(len({p.untyped_storage().data_ptr() for _,p in active})==18,"Nonaliased active parameter blocks")
    return active

def compare_gradients(active,recursive,native):
    need(len(recursive)==len(native)==len(active)==18,"All parameter gradients")
    rows=[];passed=True
    for (name,p),a,b in zip(active,recursive,native):
        need(a.shape==b.shape==p.shape and a.dtype==b.dtype==p.dtype,"Gradient word layout")
        finite=bool(torch.isfinite(a).all() and torch.isfinite(b).all())
        row={"name":name,"finite":finite,"coordinates":p.numel()}
        if finite:
            x=a.to(torch.float64);y=b.to(torch.float64);delta=(x-y).abs()
            bound=1e-10+2e-6*torch.maximum(x.abs(),y.abs())
            l2=float(torch.linalg.vector_norm(x-y))
            normx=float(torch.linalg.vector_norm(x));normy=float(torch.linalg.vector_norm(y))
            l2_bound=1e-11+2e-6*max(normx,normy)
            ok=bool((delta<=bound).all()) and l2<=l2_bound
            row.update(passed=ok,max_absolute_error=float(delta.max()),
                maximum_component_error_ratio=float((delta/bound).max()),
                l2_error=l2,l2_bound=l2_bound,recursive_l2=normx,native_l2=normy,
                recursive_zero_coordinates=int((a==0).sum()),
                native_zero_coordinates=int((b==0).sum()))
        else:
            ok=False;row["passed"]=False
        passed=passed and ok;rows.append(row)
    return {"passed":passed,"blocks":rows,
        "component_bound":"1e-10 + 2e-6 * max(abs(a),abs(b))",
        "block_l2_bound":"1e-11 + 2e-6 * max(norm(a),norm(b))",
        "scope":"Same live graph composition agreement; not independent physics or loss differentiation.",
        "all_blocks_required_nonzero":False,
        "rounding_scope":"Engineering mixed-F32/F64 consistency profile, not a rounding-error proof."}

def propose_parameters(full,active,gradients):
    need(len(active)==len(gradients)==18,"Complete active gradient")
    squares=torch.zeros((),dtype=torch.float64)
    for (_,p),g in zip(active,gradients):
        need(g.shape==p.shape and g.dtype==p.dtype and bool(torch.isfinite(g).all()),
             "Finite gradient before the single proposal")
        squares=squares+g.to(torch.float64).square().sum()
    need(bool(torch.isfinite(squares)),"Finite global norm")
    norm=float(torch.sqrt(squares));step=.125/max(1.,norm)
    changed={};details=[];actual_delta_squares=torch.zeros((),dtype=torch.float64)
    with torch.no_grad():
        for (name,p),g in zip(active,gradients):
            bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
            old64=p.to(torch.float64)
            scaled=g.to(torch.float64)*step
            trial=old64+scaled
            need(bool(torch.isfinite(trial).all()),"Finite unprojected proposal")
            clipped=trial.clamp(-bound,bound)
            after=clipped.to(p.dtype).clone()
            changed[name]=after
            delta=after.to(torch.float64)-old64
            actual_delta_squares=actual_delta_squares+delta.square().sum()
            details.append({"name":name,"box":bound,
              "clipped_coordinates":int((trial!=clipped).sum()),
              "delta_l2":float(torch.linalg.vector_norm(delta))})
        result=tuple((name,changed[name] if name in changed else p.detach().clone())
                     for name,p in full)
    return result,{"schema":"one-fixed-projected-ascent-v1","global_gradient_l2":norm,
       "step":step,"step_f64_le":struct.pack("<d",step).hex(),
       "global_actual_word_delta_l2":float(torch.sqrt(actual_delta_squares)),
       "actual_delta_enforced_at_most_one_eighth":False,
       "ideal_projection_bound":"Real arithmetic has norm <= 1/8; F32 casting is separate.",
       "step_rule":"(1/8)/max(1,global_grad_l2)",
       "arithmetic":"Separate eager F64 gradient multiplication, addition, box clamp, cast to original dtype",
       "blocks":details,"updates":1,"line_search":False,"acceptance_selection":False,
       "finite_step_improvement_guaranteed":False}
