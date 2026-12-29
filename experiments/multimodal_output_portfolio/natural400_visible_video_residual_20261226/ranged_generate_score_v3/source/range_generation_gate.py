"""Complete generation closure before any private target body is opened."""
from fractions import Fraction
from pathlib import Path
from fresh_io import canonical,parse,stable
from range_stage_common import need,identity
from range_group_storage import read_closed
import fresh_generate as generation

def expected_generation_calls(repaired):
    need(type(repaired) is int and 0<=repaired<=16,"Actual number of routed repairs")
    return {"fresh_admit_observed":16,"residual_missing":16,"residual_input_forward":16,
        "residual_q_initial":16,"residual_state_words":16,"residual_root_heads":16,
        "fresh_visible_geometry":32,"fresh_fixed_decision":48,"fresh_actual_compose":48,
        "fresh_path_tariff":48,"fresh_video_block":256+16*repaired,
        "fresh_video_complete":16+repaired,"fresh_hard_video_check":16+repaired}

def check_meter(record,phase,expected):
    want={phase+":"+name:count for name,count in expected.items()}
    need(set(record["calls"])==set(want) and not record["logging_errors"]
         and not record["open_call_ids"] and record["arithmetic"]=={},
         "Only the declared actual wrapper calls; no omitted open or logging failures")
    for key,count in want.items():
        need(record["calls"][key]=={"requested":count,"attempted":count,"returned":count,
             "failed":0,"refused_before_call":0} and record["recorded_by_role"].get(key)==count
             and record["retained_by_role"].get(key)==count,
             "Actual requests/attempts/returns/recorded/durable agree: "+key)
    total=sum(expected.values())
    need(set(record["recorded_by_role"])==set(record["retained_by_role"])==set(want)
         and record["actual_returned_calls"]==record["recorded_return_calls"]
             ==record["durable_return_calls"]==total
         and record["pending_return_ids"]==record["actual_returned_without_complete_capture_ids"]==[]
         and record["frontier"]["pending_complete_frames"]==0
         and record["frontier"]["open_frame"] is None and record["frontier"]["poisoned"] is False,
         "Only the complete flushed actual ledger may become a success result")
    return total

def export_payloads(cohort,gate,output):
    need(generation.ready(cohort)==gate,"Complete live generation before export")
    rows=[]
    for i,arms in enumerate(cohort):
        for a,row in enumerate(arms):
            emitted=row["emitted"]["payloads"]
            need(type(emitted) is tuple and len(emitted)==4,"All four actual hard payloads")
            records=[]
            for mode,raw in enumerate(emitted):
                need(type(raw) is bytes,"Complete original immutable hard bytes")
                records.append(output.put("generated/%02d/%d/%d.raw"%(i,a,mode),raw))
            rows.append({"ordinal":i,"arm_index":a,"mode":row["mode"],
                         "generation_identity":row["identity"],"payloads":records})
    need(len(rows)==48 and sum(len(r["payloads"]) for r in rows)==192,"Complete 48/192 export")
    return rows

class GraphView:
    """Resolve recorded graph aliases only; never instantiate saved Python classes."""
    def __init__(self,value):
        self.nodes={}
        def visit(v):
            if type(v) is dict:
                if "object_id" in v:
                    token=v["object_id"]
                    need(type(token) is int and token not in self.nodes,"Unique fully expanded object node")
                    self.nodes[token]=v
                for x in v.values():visit(x)
            elif type(v) is list:
                for x in v:visit(x)
        visit(value)
    def resolve(self,v):
        if type(v) is dict and set(v)=={"object_ref"}:
            need(v["object_ref"] in self.nodes,"Resolvable saved graph alias")
            return self.nodes[v["object_ref"]]
        return v
    def fields(self,v):
        v=self.resolve(v)
        need(type(v) is dict and set(v)=={"object_id","dict_items"},"Complete saved dictionary")
        d={}
        for k,x in v["dict_items"]:
            need(type(k) is str and k not in d,"Unique saved field name")
            d[k]=x
        return d
    def plain(self,v):
        v=self.resolve(v)
        if v is None or type(v) in (str,bool,int):
            return v
        need(type(v) is dict,"Only bounded saved scalar/container values")
        if set(v)=={"object_id","dict_items"}:
            return {k:self.plain(x) for k,x in self.fields(v).items()}
        if set(v)=={"object_id","tuple"}:
            return tuple(self.plain(x) for x in v["tuple"])
        if set(v)=={"object_id","list"}:
            return [self.plain(x) for x in v["list"]]
        if set(v)=={"python_float_hex","ieee754_le_hex"}:
            return float.fromhex(v["python_float_hex"])
        import n4_fraction
        if set(v)==n4_fraction.FIELDS:
            return n4_fraction.decode(v)
        raise ValueError("No class or array reconstruction in scalar result readback")
    def items(self,v):
        v=self.resolve(v)
        need(type(v) is dict and set(v)=={"object_id","tuple"},"Exact saved tuple")
        return v["tuple"]

def close_readback(cohort,gate,payloads,meter_record,capture_name,root,output,
                   close_return,capture_names):
    need(generation.ready(cohort)==gate,
         "Closed original store and complete live cohort")
    repaired=sum(int(row[2]["decision"]["repair"]) for row in cohort)
    total=check_meter(meter_record,"generation",expected_generation_calls(repaired))
    need(total==560+18*repaired,"Frozen science count expression")
    selected,typed=read_closed(Path(root),capture_names,(capture_name,),"generation",meter_record,
        close_return,1220+36*repaired,total,output)
    got=selected[capture_name]
    receipt=got["manifest"]
    need(receipt["name"]==capture_name and receipt["status"]=="complete","Complete all-generation snapshot")
    graph=GraphView(got["value"]);top=graph.fields(got["value"])
    need(top["actual_shared_root_count"]==16 and top["actual_full_head_examples"]==64
         and top["deployment_each_arm_requires_its_own_root_work"] is True,
         "Shared engineering preparation is disclosed; each deployment tariff still owns its root")
    saved=graph.items(top["cohort"])
    need(len(saved)==16,"All sixteen saved cohort rows")
    checked=[]
    for i,(saved_arms,actual_arms) in enumerate(zip(saved,cohort)):
        arms=graph.items(saved_arms);need(len(arms)==3,"All three saved arms")
        for a,(item,actual) in enumerate(zip(arms,actual_arms)):
            row=graph.fields(item)
            need(row["identity"]==actual["identity"] and row["mode"]==generation.MODES[a]
                 and all(row[k]==0 for k in ("actual_physical_ticks","actual_actor_calls",
                     "actual_innovation_calls","actual_c0_calls","target_accesses")),
                 "Saved generation identity/scope matches the complete live return")
            emitted=graph.fields(row["emitted"]);refs=graph.items(emitted["payloads"])
            need(len(refs)==4,"All original saved hard modes")
            descs=[]
            for m,ref in enumerate(refs):
                need(type(ref) is dict and set(ref)=={"python_bytes","length"},
                     "Original immutable-byte record")
                raw=got["byte_values"][ref["python_bytes"]]
                record=payloads[3*i+a]["payloads"][m]
                need(raw==actual["emitted"]["payloads"][m] and len(raw)==ref["length"]
                     and identity(raw)=={k:record[k] for k in ("bytes","sha256")}
                     and stable(output.root/record["name"],32768)==raw,
                     "Saved return, original live bytes and exported hard payload agree")
                descs.append({k:record[k] for k in ("name","bytes","sha256")})
            checked.append({"ordinal":i,"arm_index":a,"mode":actual["mode"],
                            "generation_identity":actual["identity"],"payloads":descs})
    proof={"schema":"natural400.ranged-generation-closed.v3","complete":True,
        "capture_name":capture_name,"capture_sequence":receipt["capture_sequence"],
        "complete_capture_manifest_sha256":receipt["frame"]["manifest_sha256"],
        "rows":16,"bundles":48,"hard_payloads":192,"payload_records":checked,
        "actual_routed_repairs":repaired,"actual_wrapper_calls":total,"actual_counts":meter_record,
        "generation_gate":gate,"storage_closed_before_readback":True,
        "group_close":typed["checkpoint"],"group_acknowledged_complete":True,
        "all_complete_typed_captures_read":True,"complete_typed_capture_count":typed["capture_count"],
        "typed_readback":identity(stable(output.root/"GENERATION_TYPED_READBACK.json",8*1024**2)),
        "full_capture_arrays_verified":len(got["array_bytes"]),
        "full_capture_byte_objects_verified":len(got["byte_values"]),
        "target_bodies_opened":0,"owner_parameter_updates":0,
        "new_foundation_calls":0,"physical_ticks":0,"actor_calls":0,"innovation_calls":0,"c0_calls":0}
    output.json("GENERATION_CLOSED.json",proof)
    return proof

def scoring_counts(record):
    expected={"fresh_actual_target_decode":64,"fresh_actual_joint_quality":48,
              "fresh_external_exp":48,"fresh_analytic_H_decision":16}
    total=check_meter(record,"scoring",expected)
    need(total==176,"Original scoring wrapper count")
    return total
