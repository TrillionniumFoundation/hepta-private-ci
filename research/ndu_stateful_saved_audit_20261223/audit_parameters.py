"""Full mixed-word parameter, gradient and fixed one-step proposal audit.

No automatic differentiation or neural forward is run. Reduction comparisons
are saved-record consistency checks under an explicit floating arithmetic
allowance; the producer's scientific gradient thresholds are not widened.
"""
from dataclasses import dataclass
import math
import struct
from audit_words import need,fields,same,parse,sha,digest,unpack,ACTIVE,DIMS

BASE=(("base.adapter_w",(4,4,768),"<f4"),("base.adapter_b",(4,4),"<f4"),
      ("base.flow1_w",(32,44),"<f4"),("base.flow1_b",(32,),"<f4"),
      ("base.flow2_w",(16,32),"<f4"),("base.flow2_b",(16,),"<f4"),
      ("base.policy_w",(5,22),"<f4"),("base.policy_b",(5,),"<f4"))
BASE+=tuple(("base.head%d_%s"%(m,k),(d,16) if k=="w" else (d,),"<f4")
            for m,d in enumerate(DIMS) for k in ("w","b"))
FULL=BASE+ACTIVE[-6:]
HEAD_SHA="90fab334794c9dbfae2b1eaf8d64fd97497cd14ca6c615a53686ac18d24b6654"
LAYOUT_SHA="4fc62b34f96f6ebe23bb8e516ec91fd0d2e81177e056a0c987ed1a3e63a3e3d0"


@dataclass(frozen=True)
class ParameterAudit:
    before: dict
    after: dict
    physical_signature: str
    summary: dict


def read_arrays(bundle,prefix,expected=None):
    raw=bundle.read(prefix+".words");layout=parse(bundle.read(prefix+".layout.json"))
    fields(layout,("schema","bytes","sha256","arrays"),"Exact mixed-array schema")
    same(layout["schema"],"stateful-joint-binary-arrays-v1","New mixed-array schema")
    same(layout["bytes"],len(raw),"Whole array byte count")
    need(digest(layout["sha256"])==sha(raw) and len(raw)<=4194304,"Whole complete array SHA/cap")
    rows=layout["arrays"]
    need(type(rows) is list and len(rows)<=1024,"Bounded exact array rows")
    if expected is not None:
        need(len(rows)==len(expected),"Complete prescribed array layout")
    offset=0;blocks={};descriptors={}
    for index,row in enumerate(rows):
        fields(row,("name","shape","dtype","offset","bytes","sha256","all_finite"),
               "Complete array descriptor")
        name=row["name"];shape=row["shape"];dtype=row["dtype"]
        need(type(name) is str and name and name not in blocks and len(name)<=256
             and type(shape) is list and len(shape)<=8
             and all(type(n) is int and 0<n<=1048576 for n in shape)
             and dtype in ("<f4","<f8"),"Typed unique full arrays, scalar shape[] preserved")
        count=math.prod(shape);size=count*(4 if dtype=="<f4" else 8)
        need(size<=4194304,"Bounded array extent")
        if expected is not None:
            n,s,d=expected[index]
            same(name,n,"Exact ordered array name");same(shape,list(s),"Exact shape")
            same(dtype,d,"Exact stored precision")
        same(row["offset"],offset,"Contiguous offset");same(row["bytes"],size,"Complete shape extent")
        part=raw[offset:offset+size];unpack(part,dtype,tuple(shape))
        need(digest(row["sha256"])==sha(part),"Every complete array SHA")
        same(row["all_finite"],True,"Independent finite word check")
        blocks[name]=part;descriptors[name]=(tuple(shape),dtype);offset+=size
    need(offset==len(raw),"No unaccounted binary words")
    return blocks,descriptors,{"words_bytes":len(raw),"words_sha256":sha(raw),
                              "layout_sha256":sha(bundle.read(prefix+".layout.json")),"blocks":len(rows)}


def old_checkpoint(raw,layout_raw):
    need(type(raw) is bytes and len(raw)==3308588 and sha(raw)==HEAD_SHA,
         "Fixed complete original head8 words")
    need(len(layout_raw)==5415 and sha(layout_raw)==LAYOUT_SHA,"Fixed original layout")
    meta=parse(layout_raw)
    same(meta["schema"],"natural-phase-complete-f32-checkpoint-v1","Original checkpoint schema")
    same(meta["arm"],"phase_trainable","Previously fixed original arm")
    same(meta["sha256"],HEAD_SHA,"Original seal")
    same(meta["parameters"],827147,"Original coordinate count")
    same(meta["active_parameters"],827147,"Original activity")
    original=BASE+(("phase.bias_0",(4,),"<f4"),("phase.U_1",(4,4),"<f4"),
                   ("phase.bias_1",(4,),"<f4"))
    rows=meta["layout"];need(type(rows) is list and len(rows)==19,"All original19 rows")
    offset=0;parts={}
    for row,(name,shape,_) in zip(rows,original):
        size=4*math.prod(shape)
        fields(row,("name","shape","offset","bytes","requires_grad"),"Original layout row")
        same(row,{"name":name,"shape":list(shape),"offset":offset,"bytes":size,"requires_grad":True},
             "Exact original names/order/extent")
        part=raw[offset:offset+size];unpack(part,"<f4",shape);parts[name]=part;offset+=size
    need(offset==len(raw),"Original full byte coverage")
    phase=meta["phase"]
    need(phase["steps"]==4 and phase["center"]==-.2 and phase["scale"]==.1
         and phase["held_U_0"]==[[0.],[0.],[0.],[0.]] and phase["train_body"] is True,
         "Fixed original phase contract")
    signature=phase["signature_repr"]
    need(type(signature) is str and 0<len(signature)<=32768,"External fixed physical signature")
    return parts,signature


def _values(raw,dtype):
    return tuple(x[0] for x in struct.iter_unpack("<f" if dtype=="<f4" else "<d",raw))


def _norm(values):
    value=math.sqrt(math.fsum(x*x for x in values))
    need(math.isfinite(value),"Finite independent norm")
    return value


def _number(value):
    need(type(value) is float and math.isfinite(value),"Finite original JSON F64 metadata")
    return value


def reduction_match(observed,reference,n,label):
    """Prospective consistency bound, not a gate tolerance or a libm proof."""
    value=_number(observed)
    allowance=16*(n+16)*(2.0**-52)*max(1.,abs(value),abs(reference))
    need(abs(value-reference)<=allowance,"Independent saved reduction metadata: "+label)
    return {"absolute_error":abs(value-reference),"allowed_absolute_error":allowance}


def _identities(parts):
    return {name:{"bytes":len(raw),"sha256":sha(raw)} for name,raw in parts.items()}


def verify_parameters(bundle,head8_raw,head8_layout):
    before,_,binfo=read_arrays(bundle,"train/parameters/before",FULL)
    after,_,ainfo=read_arrays(bundle,"train/parameters/after",FULL)
    recursive,_,rinfo=read_arrays(bundle,"train/parameters/gradient_recursive",ACTIVE)
    native,_,ninfo=read_arrays(bundle,"train/parameters/gradient_native",ACTIVE)
    original,signature=old_checkpoint(head8_raw,head8_layout)
    for name,shape,dtype in FULL:
        old=before[name];new=after[name]
        if name.startswith("base."):
            need(old==original[name],"Every old base block is exact head8")
        elif name in ("phase.bias_0","phase.U_1","phase.bias_1"):
            lifted=b"".join(struct.pack("<d",x) for x in _values(original[name],"<f4"))
            need(old==lifted,"Exact original body lift")
        elif name=="phase.U_0":
            need(old==struct.pack("<4d",*(1/16,)*4),"Fixed nonzero held-input coupling")
        else:
            need(old==bytes(8*math.prod(shape)),"Exact positive-zero new public projection")
        if name.startswith("base.flow"):
            need(new==old,"All1968 unused flow words unchanged")
        else:
            bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
            need(all(abs(v)<=bound for raw in (old,new) for v in _values(raw,dtype)),
                 "Initial and final finite parameter box")
    comparison=parse(bundle.read("train/COMPARISON.json"))
    fields(comparison,("passed","blocks","component_bound","block_l2_bound","scope",
          "all_blocks_required_nonzero","rounding_scope","all_intermediate_gradients_finite",
          "value_comparison_passed"),"Exact frozen gradient comparison schema")
    same(comparison["component_bound"],"1e-10 + 2e-6 * max(abs(a),abs(b))","Original component gate")
    same(comparison["block_l2_bound"],"1e-11 + 2e-6 * max(norm(a),norm(b))","Original block gate")
    same(comparison["all_blocks_required_nonzero"],False,"Structural zero gradients allowed")
    need(type(comparison["blocks"]) is list and len(comparison["blocks"])==18,"All18 gradient gates")
    gradient_rows=[];sum_squares=[];all_coordinate_count=0
    for (name,shape,dtype),row in zip(ACTIVE,comparison["blocks"]):
        a=_values(recursive[name],dtype);b=_values(native[name],dtype);n=len(a)
        need(n==math.prod(shape),"Full gradient coordinate coverage")
        fields(row,("name","finite","coordinates","passed","max_absolute_error",
            "maximum_component_error_ratio","l2_error","l2_bound","recursive_l2","native_l2",
            "recursive_zero_coordinates","native_zero_coordinates"),"Complete saved comparison row")
        same(row["name"],name,"Ordered gradient identity");same(row["finite"],True,"All gradient words finite")
        same(row["coordinates"],n,"All gradient coordinates")
        error=tuple(abs(x-y) for x,y in zip(a,b))
        bounds=tuple(1e-10+2e-6*max(abs(x),abs(y)) for x,y in zip(a,b))
        na=_norm(a);nb=_norm(b);nd=_norm(error);l2_bound=1e-11+2e-6*max(na,nb)
        passed=all(e<=limit for e,limit in zip(error,bounds)) and nd<=l2_bound
        same(row["passed"],passed,"Recomputed unchanged scientific consistency gate")
        need(passed,"Saved gradients failed the unchanged consistency gate")
        same(row["recursive_zero_coordinates"],sum(x==0 for x in a),"Complete recursive zero count")
        same(row["native_zero_coordinates"],sum(x==0 for x in b),"Complete native zero count")
        same(row["max_absolute_error"],max(error),"Exact component maximum")
        ratio=max(e/limit for e,limit in zip(error,bounds))
        checks={key:reduction_match(row[key],v,n,key) for key,v in (
            ("maximum_component_error_ratio",ratio),("l2_error",nd),("l2_bound",l2_bound),
            ("recursive_l2",na),("native_l2",nb))}
        gradient_rows.append({"name":name,"coordinates":n,"passed":True,"metadata_checks":checks,
                              "max_absolute_error":max(error),"l2_error":nd})
        sum_squares.extend(x*x for x in a);all_coordinate_count+=n
    need(all_coordinate_count==825228,"Exactly825228 saved coordinates in each gradient")
    same(comparison["passed"],True,"Successful full gradient comparison")
    same(comparison["all_intermediate_gradients_finite"],True,"Saved producer intermediate status")
    same(comparison["value_comparison_passed"],True,"Saved producer value gate; separately recomputed by proxy reader")
    norm=math.sqrt(math.fsum(sum_squares))
    proposal=parse(bundle.read("train/PROPOSAL.json"))
    fields(proposal,("schema","global_gradient_l2","step","step_f64_le",
        "global_actual_word_delta_l2","actual_delta_enforced_at_most_one_eighth",
        "ideal_projection_bound","step_rule","arithmetic","blocks","updates","line_search",
        "acceptance_selection","finite_step_improvement_guaranteed"),"Fixed one-step proposal schema")
    same(proposal["schema"],"one-fixed-projected-ascent-v1","Single update source")
    norm_check=reduction_match(proposal["global_gradient_l2"],norm,825228,"global norm")
    recorded_norm=proposal["global_gradient_l2"];step=_number(proposal["step"])
    need(0<step<=.125 and step==.125/max(1.,recorded_norm),"Frozen step from the saved complete-gradient norm")
    need(proposal["step_f64_le"]==struct.pack("<d",step).hex(),"Exact saved scalar step word")
    same(proposal["step_rule"],"(1/8)/max(1,global_grad_l2)","No extra optimizer or line search")
    for key,value in (("updates",1),("line_search",False),("acceptance_selection",False),
                      ("finite_step_improvement_guaranteed",False),
                      ("actual_delta_enforced_at_most_one_eighth",False)):
        same(proposal[key],value,"Proposal scope "+key)
    need(type(proposal["blocks"]) is list and len(proposal["blocks"])==18,"All changed parameter rows")
    deltas=[];update_rows=[]
    for (name,shape,dtype),row in zip(ACTIVE,proposal["blocks"]):
        old=_values(before[name],dtype);gradient=_values(recursive[name],dtype)
        bound=1 if name in ("phase.U_0","phase.U_1","projection.weight") else 4
        output=bytearray();clip_count=0;delta=[]
        for o,g in zip(old,gradient):
            product=g*step
            trial=o+product
            need(math.isfinite(product) and math.isfinite(trial),"Finite separately rounded F64 arithmetic")
            clipped=max(-bound,min(bound,trial));clip_count+=int(trial!=clipped)
            word=struct.pack("<f" if dtype=="<f4" else "<d",clipped)
            rounded=struct.unpack("<f" if dtype=="<f4" else "<d",word)[0]
            output.extend(word);delta.append(rounded-o)
        need(bytes(output)==after[name],"Every F64 multiply/add/clamp/cast output word")
        fields(row,("name","box","clipped_coordinates","delta_l2"),"Complete update row")
        same(row["name"],name,"Updated block");same(row["box"],bound,"Frozen projection box")
        same(row["clipped_coordinates"],clip_count,"Every clipping event")
        check=reduction_match(row["delta_l2"],_norm(delta),len(delta),"block delta")
        update_rows.append({"name":name,"coordinates":len(delta),"clipped_coordinates":clip_count,
                            "after_sha256":sha(after[name]),"delta_l2_metadata":check})
        deltas.extend(delta)
    delta_check=reduction_match(proposal["global_actual_word_delta_l2"],_norm(deltas),825228,"global actual delta")
    input_bindings=parse(bundle.read("train/INPUT_BINDINGS.json"))
    post=parse(bundle.read("train/IDENTITIES_AFTER.json"))
    same(input_bindings["parameters"],_identities(before),"Original before parameter seal")
    same(post["parameters"],_identities(before),"Original live tensors preserved after candidate construction")
    same(post["original_parameter_words_unchanged"],True,"No in-place update")
    return ParameterAudit({n:before[n] for n,_,_ in ACTIVE},{n:after[n] for n,_,_ in ACTIVE},
        signature,{"before":binfo,"after":ainfo,"gradient_recursive":rinfo,"gradient_native":ninfo,
          "full_blocks":22,"active_blocks":18,"coordinates_per_gradient":825228,
          "before_full_parameter_identities":_identities(before),
          "after_full_parameter_identities":_identities(after),
          "unused_flow_coordinates_preserved":1968,"gradient_rows":gradient_rows,"update_rows":update_rows,
          "global_norm_metadata":norm_check,"global_delta_metadata":delta_check,
          "update_words_recomputed":True,"gradients_recomputed":False,
          "all_intermediate_status_independently_checked_here":False,
          "scope":"Complete saved parameter gradients and one update, not an independent VJP.",
          "reduction_allowance":"16*(n+16)*2^-52*max(1,abs(original),abs(reference)); saved metadata only, original component/L2 gates unchanged."})
