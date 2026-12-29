"""Plain scalar-table projection from four exact completed Objective captures.

The old typed decoder reads the entire selected capture, including inert owner
and physical arrays. No captured class is imported, instantiated or executed.
Only the small explicitly listed fields below leave this projection.
"""
import gc
from pathlib import Path
import numpy as np
from integration_io import record
from natural400_retained_words import unpack,class_fields
from n4_return_pack import scan_log,RecordReader,parse_json,FILE
from n4_return_reader import _expand_capture
from ref_contract import PATHS,INTERNAL,EXTRA,EMIT_FEE,CONTINUE_FEE,PROFILE
from ref_contract import array,finite,identity,word,same,NATIVE_FLOATS

def _tuple_floats(value,n):
    if type(value) is not tuple or len(value)!=n:raise ValueError("Fixed scalar tuple extent")
    return tuple(finite(x) for x in value)

def project(obj,expected,base_fees):
    o=class_fields(obj,"natural400_objective_walsh_native.Objective")
    t=class_fields(o["tree"],"natural400_walsh_core.Tree")
    owner=class_fields(t["owner"],"natural400_walsh_core.Owner")
    input_tape=class_fields(t["input_tape"],"natural400_input.Tape")
    kernel=class_fields(t["kernel"],"natural400_kernel.FrozenInnovationKernel")
    if (o["identity"]!=expected["objective"] or t["identity"]!=expected["tree"]
        or owner["identity"]!=expected["owner"] or t["static"] is not False
        or len(t["packets"])!=2 or tuple(o["paths"])!=PATHS
        or set(t["nodes"])!=set(PATHS) or o["scope"]!="qualification_only_independent_leaf_inputs"):
        raise ValueError("Exact authenticated dynamic N2 Objective")
    for key in ("identity",):identity(o[key]);identity(t[key]);identity(owner[key])
    if (word(o["recursive_ndu"])!=word(expected["recursive_ndu"])
            or word(o["external_ce"])!=word(expected["external_ce"])):
        raise ValueError("Original result and captured scalar words disagree")
    if (o["binding"]["core_tree_identity"]!=t["identity"]
        or o["binding"]["owner_identity"]!=owner["identity"]
        or o["binding"]["input_identity"]!=input_tape["identity"]):
        raise ValueError("Original objective/tree/owner/input binding")
    for field in ("gross","moments","values","action_values","action_posteriors"):
        if set(o[field])!=set(PATHS):raise ValueError("Complete aligned terminal/node maps")
    wanted_steps={(p,a) for p in INTERNAL for a in (1,2)}
    if set(o["implicit_steps"])!=wanted_steps:raise ValueError("Exactly ten batch C0 steps")
    extra=array(t["qualification_initial_fee"],(2,))
    if not same(extra,np.array(EXTRA,dtype="<f8")):raise ValueError("Frozen independent initial fees")
    row_fixed=array(o["row_fixed_fees"],(2,))
    expected_fixed=np.array(base_fees,dtype="<f8")+extra
    if not same(row_fixed,expected_fixed):raise ValueError("Saved upfront fee must be old plus extra exactly once")
    context_values=array(o["context_values"],(2,))
    context_posterior=array(o["context_posterior"],(2,))
    if (o["metrics"].get("native_regression_profile") is not True
        or o["metrics"]["c0_scalar_forward_calls"]!=20
        or o["metrics"]["row_fixed_fee_scope"]!="base_init_setup_copy_plus_declared_extra_initial_once_at_root"):
        raise ValueError("Original native-regression/current-fee profile")
    nodes={}
    for p in PATHS:
        n=class_fields(t["nodes"][p],"natural400_walsh_core.Node")
        if n["path"]!=p:raise ValueError("Node/path identity")
        policy=array(n["policy"],(2,3));log_policy=array(n["log_policy"],(2,3),log=True)
        log_reach=array(n["log_reach"],(2,),log=True)
        if not np.isfinite(log_reach).all():raise ValueError("Every stored path has live support")
        if len(p)<2:
            if np.any(policy<1/16) or np.any(policy>1) or not np.isfinite(log_policy).all():
                raise ValueError("Original interior floored action policy")
        elif (not same(policy,np.array([[1.,0.,0.],[1.,0.,0.]],dtype="<f8"))
              or not same(log_policy,np.array([[0.,-np.inf,-np.inf],[0.,-np.inf,-np.inf]],dtype="<f8"))):
            raise ValueError("Forced terminal Emit policy")
        gross=array(o["gross"][p],(2,));moment=array(o["moments"][p],(2,))
        if np.any(gross<0) or np.any(gross>1) or np.any(moment<=0):
            raise ValueError("Stored G in [0,1], positive independent net M")
        nodes[p]={"path":p,"node_identity":identity(n["identity"]),
            "state_identity":identity(n["state_identity"]),
            "policy":policy,"log_policy":log_policy,"log_reach":log_reach,
            "gross":gross,"moment":moment,
            "saved_value":array(o["values"][p],(2,)),
            "saved_actions":array(o["action_values"][p],(2,3)),
            "saved_posterior":array(o["action_posteriors"][p],(2,3)),"steps":{}}
        emit=gross-EMIT_FEE
        if not same(nodes[p]["saved_actions"][:,0],emit):
            raise ValueError("Original gross minus Emit fee words")
        for a in ((1,2) if len(p)<2 else ()):
            signal=class_fields(n["signals"][a],"natural400_kernel.SignalStep")
            probability=array(signal["probability_plus"],(2,))
            step=class_fields(o["implicit_steps"][p,a],"hcsn_weighted_adapter.StateStep")
            if (step["profile"]!=PROFILE or step["layout"]!="HCSNQ001/F64/boundary8-active8x40-age8x8-escape8"
                or len(step["steps"])!=2 or len(step["features"])!=2):
                raise ValueError("Exact original two-row StateStep")
            fees=_tuple_floats(step["current_fees"],2)
            net_values=_tuple_floats(step["values"],2)
            if any(word(x)!=word(CONTINUE_FEE) for x in fees):
                raise ValueError("Current Refine fee outside the cubic")
            rows=[]
            for i in range(2):
                s=class_fields(step["steps"][i],"native_weighted_adapter.NativeScalarStep")
                if s["profile"]!=PROFILE:raise ValueError("Exact native scalar profile")
                coefficient=_tuple_floats(s["coefficients"],3)
                increments=_tuple_floats(s["increments"],2)
                q,pplus=finite(s["complement"]),finite(s["probability_plus"])
                if (not 1/16<=pplus<=15/16 or q<=0 or word(q)!=word(1.0-pplus)
                    or word(pplus)!=word(float(probability[i])) or increments[0]==increments[1]):
                    raise ValueError("Stored true visible two-atom weights/increments")
                for value,bounds in zip(coefficient,((.05,.125),(.02,.0625),(.10,.25))):
                    if not bounds[0]<=value<=bounds[1]:raise ValueError("Original preference box")
                minus,plus=p+((a,-1),),p+((a,1),)
                ym=float(o["values"][minus][i]);yp=float(o["values"][plus][i])
                primal=dict(s["native_primal"])
                wanted_words=tuple(word(x) for x in (q,pplus,*increments,ym,yp))
                if (primal["input_words"]!=wanted_words or primal["authority"]!="DENY_ALL"
                    or primal["convention"]!="Increment" or primal["duration_micros"]!=1000000
                    or any(not isinstance(primal[k],float) for k in NATIVE_FLOATS)
                    or primal["covariance"]<=0 or primal["increment_eigenvalue_lower_estimate"]<=0):
                    raise ValueError("Original native primal/law child binding")
                for name in NATIVE_FLOATS:finite(primal[name])
                if word(s["mean"])!=word(primal["mean_utility"]) or word(s["z"])!=word(primal["z"]):
                    raise ValueError("Original step/native mean and Z words")
                if (word(s["value"]-fees[i])!=word(net_values[i])
                    or word(net_values[i])!=word(float(nodes[p]["saved_actions"][i,a]))):
                    raise ValueError("Original current fee applied after cubic once")
                feature=_tuple_floats(step["features"][i],8)
                rows.append({"row":i,"raw_weights":(q,pplus),"increments":increments,
                    "coefficients":coefficient,"features":feature,"current_fee":fees[i],
                    "saved_children":(ym,yp),"saved_native":primal,
                    "saved_value":finite(s["value"]),"saved_net":net_values[i],
                    "saved_residual":finite(s["residual"]),"saved_denominator":finite(s["denominator"]),
                    "original_conditioning_digest":identity(s["conditioning_digest"]),
                    "old_closed_box_margin":finite(s["monotonicity_margin"])})
            nodes[p]["steps"][a]=tuple(rows)
    identities={"tree":t["identity"],"objective":o["identity"],"owner":owner["identity"],
        "input":identity(input_tape["identity"]),"kernel":identity(kernel["source_id"])}
    return {"identities":identities,"nodes":nodes,"base_setup_copy":tuple(base_fees),
        "extra_initial":extra,"row_fixed_fees":row_fixed,"saved_context_values":context_values,
        "saved_context_posterior":context_posterior,"saved_recursive_ndu":o["recursive_ndu"],
        "saved_external_ce":o["external_ce"],
        "saved_external_path_posterior":array(o["external_path_posterior"],(2,21)),
        "saved_physical_path_mass":array(o["physical_path_mass"],(2,21)),
        "scope":"Projected only from authenticated original complete capture; no class reconstruction"}

class Tables:
    """Reader lifetime is external to the recorder-visible scalar argument graph."""
    def __init__(self,group,retain):
        self.group=group;self.retain=retain
        self.path=Path(group["root"])/group["output"]/"science/records"/FILE
        self.index=scan_log(self.path);self.reader=RecordReader(self.path)
        try:
            events=[parse_json(self.reader.raw(e,e["sha256"])) for e in self.index["events"][-8:]]
            rows=[e["data"] for e in events if e["tag"]=="complete_return_index"]
            if len(rows)!=1:raise ValueError("One final completed-return index")
            calls=rows[0]["calls"]
            if len(calls)!=group["named_calls"]:raise ValueError("Original complete return membership")
            self.rows=sorted((int(k),v) for k,v in calls.items()
                if v["phase"]==group["phase"] and v["operation"]=="native_objective_independent")
            if len(self.rows)!=group["objective_returns"]:raise ValueError("Original fixed objective matrix")
        except BaseException:
            self.reader.close()
            raise

    def extract(self,index,expected,base_fees):
        if type(index) is not int or index not in self.group["selected_indices"]:
            raise ValueError("Only prefrozen original objective positions")
        number,row=self.rows[index];name="call_%06d_return"%number
        if row["capture"]!=name:raise ValueError("Objective call/capture identity")
        target=self.index["captures"].get(name)
        if target is None or target["status"]!="complete":raise ValueError("Complete original capture")
        evidence={"original_aggregate":str(self.path),"aggregate_identity":self.group["frames"],
            "original_call_id":number,"capture":name,"frame":target["frame"],"graph":target["graph"],
            "original_frame_count":self.index["frame_count"],
            "all_selected_capture_fields_decoded_as_inert_data":True}
        self.retain("capture_projection_request",evidence)
        obj=unpack(_expand_capture(target,self.index,self.reader))
        value=project(obj,expected,base_fees)
        value["evidence"]=evidence
        del obj
        gc.collect()
        return value

    def close(self):
        self.reader.close()
        actual=record(self.path,cap=512<<20)
        self.retain("aggregate_after",{"path":str(self.path),"actual":actual,"expected":self.group["frames"]})
        if actual!=self.group["frames"]:raise ValueError("Original aggregate changed while reading")
