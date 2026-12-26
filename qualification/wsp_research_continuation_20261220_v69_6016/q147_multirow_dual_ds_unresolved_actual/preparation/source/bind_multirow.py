"""SOURCE_ONLY. Same saved rows, completed prior gate, and original case/state identities."""
import gzip
import hashlib
import json
import struct
import zipfile
from io import BytesIO
from bind_saved_lp import SavedRows
PRIOR="wsp601614-q147-joint-exact-opposed-rows-20261221-v1"
def need(v,m):
    if not v:raise ValueError(m)
def add(c,k,n=1):c[k]=c.get(k,0)+n
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def same(b,p):return pin(b)=={k:p[k] for k in ("bytes","sha256")}
def obj(b):return json.loads(b)
def member(z,name,cap):
    x=z.getinfo(name)
    need(not x.is_dir() and 0<=x.file_size<=cap and not x.flag_bits&1,
         "bounded ordinary metadata member "+name)
    b=z.read(name);need(len(b)==x.file_size,"complete metadata member")
    return b

def bind(data,expected,budget,count,record_context,write_json):
    need(set(data)==set(expected["inputs"]),"complete frozen input roles")
    base=obj(data["base/INPUTS_FROZEN.json"])
    need(base==expected["base_input_contract"],"unchanged original335-input contract")
    for name,raw in data.items():
        if name in base["inputs"]:continue
        need(same(raw,expected["inputs"][name]),"additional metadata source "+name)
        add(count,"additional_metadata_input_files")
        add(count,"additional_metadata_input_bytes",len(raw))
    saved=SavedRows({k:data[k] for k in base["inputs"]},base,budget,count)
    prior={k:obj(data["prior/"+k+".json"]) for k in
           ("RESULT","ENTRY_RESULT","PROCESS_RECEIPT","PROTOCOL_FROZEN","OUTPUT_INDEX",
            "COMPLETE_BYTE_REVIEW")}
    r,e,p,q,ix,br=(prior[k] for k in ("RESULT","ENTRY_RESULT","PROCESS_RECEIPT",
                                    "PROTOCOL_FROZEN","OUTPUT_INDEX","COMPLETE_BYTE_REVIEW"))
    need(p["scientific_key"]==r["key"]==e["key"]==q["key"]==PRIOR,"same completed prior key")
    need(p["overall_passed"] and p["scientific_completed"] and p["collection_complete"]
         and p["full_scientific_manifest_verified"] and p["ending_source_readback_passed"]
         and not p["timeout"] and not p["unknown_launch_outcome"] and not p["errors"],
         "qualified actual preceding parent")
    need(r["scientific_completed"] and not r["errors"] and not r["denied_events"]
         and e["scientific_completed"] and e["entry_exit_code"]==0
         and same(data["prior/RESULT.json"],e["result"])
         and same(data["prior/OUTPUT_INDEX.json"],r["output_index"]),
         "complete prior result/entry/index")
    retained={x["relative_path"]:x for x in p["retained_outputs"]}
    for name in ("RESULT","ENTRY_RESULT","OUTPUT_INDEX"):
        need(same(data["prior/"+name+".json"],retained["scientific/"+name+".json"]),
             "prior actual output bytes "+name)
    need(q["inputs"]==base["inputs"]
         and same(data["base/INPUTS_FROZEN.json"],q["inputs_manifest"])
         and same(data["prior/run_obstruction.py"],q["worker"])
         and same(data["prior/opposed_rows.py"],q["sources"]["opposed_rows"]),
         "preceding gate binds same rows and source")
    need(br["all_actual_members_and_bytes_verified"] and br["archive"]==p["output_archive"]
         and same(data["prior/PROCESS_RECEIPT.json"],br["process"]),"complete preceding byte retention")
    scan=r["report"]["primary_scan"];counts=r["counts"]
    need(r["report"]["status"]=="NARROW_DIAGNOSTIC_UNRESOLVED"
         and scan["same_direction_and_opposite_proportional_coverage_qualified"]
         and scan["rows"]==18545 and counts["normal_word_gates"]==18545*147
         and counts["nonzero_unit_normals"]+counts["zero_normals"]==18545
         and all(v==0 for x in scan["conflict_counts"].values() for v in x.values()),
         "completed unit-infinity gate, no one/two-row proof; no feasibility inference")
    origins=OriginMap(data,saved,budget,count,record_context)
    write_json("ORIGINAL_CASE_AXIS.json",{
      "source":"retained CASES_FROZEN and pinned support_contract.py",
      "cases":origins.cases_compact,"old_global_axis_states":13452,
      "old_group_memberships":13452,"fresh_group_memberships":7140,
      "H_or_value_or_action_recomputation":False,"same_group_may_bind_multiple_worlds":True,
      "source_pins":origins.source_pins})
    write_json("BOUND_DUAL_INPUTS.json",{
      "saved_joint_producer":saved.report,"prior_exact_opposed_key":PRIOR,
      "unit_infinity_gate_reused":True,"same_18545_rows":True,
      "old_private_originals_redecoded_as_H_or_models":False,
      "prior_solver_marginals_still_null":True,
      "no_one_two_row_result_is_not_original_feasibility":True,
      "case_axis_pin":origins.source_pins["cases"],
      "original_old_support_source":origins.source_pins["support_contract"],
      "complete_old_and_fresh_group_memberships_resolved":True})
    return saved,origins

class OriginMap:
    def __init__(self,data,saved,budget,count,record_context):
        self.saved=saved;self.count=count;self.record_context=record_context;self.emitted={}
        proto=obj(data["producer/PROTOCOL_FROZEN.json"])
        original=[p for p in proto["inputs"].values()
                  if p["path"].endswith("/ORIGINAL_PROVENANCE.zip")]
        need(len(original)==1 and same(data["identity/ORIGINAL_PROVENANCE.zip"],original[0]),
             "same identity packet used by original joint primal")
        with zipfile.ZipFile(BytesIO(data["identity/ORIGINAL_PROVENANCE.zip"])) as z:
            names=z.namelist();need(len(names)==len(set(names)),"unique identity members")
            raw={k:member(z,"parents/"+k+".json",1048576) for k in
                 ("cases","original_binding","e6_protocol","e6_intent","e6_parent","e6_entry","e6_result")}
        p={k:obj(v) for k,v in raw.items()}
        ep=p["e6_protocol"];parent=p["e6_parent"]
        need(parent["scientific_completed"] and parent["success"] and parent["collection_complete"]
             and parent["child_exit_code"]==0 and not parent["errors"] and not parent["timeout"],
             "same actual E6 producer that consumed original support mapping")
        need(same(raw["e6_entry"],parent["entry_result"])
             and same(raw["e6_result"],parent["scientific_result"])
             and p["e6_entry"]["scientific_completed"] and p["e6_entry"]["entry_exit_code"]==0
             and p["e6_result"]["scientific_completed"]
             and not p["e6_result"]["errors"] and not p["e6_result"]["denied_events"],
             "original E6 parent/entry/result chain")
        need(same(raw["original_binding"],ep["binding_pin"])
             and same(raw["cases"],p["original_binding"]["cases_pin"])
             and same(raw["e6_protocol"],p["e6_intent"]["protocol"])
             and same(data["identity/support_contract.py"],ep["source_pins"]["support_contract.py"]),
             "actual pinned offset/membership source and CASES")
        with zipfile.ZipFile(BytesIO(data["common/COMMON_REST.zip"])) as z:
            contract=member(z,"original/SHARED_EXACT_CONTRACT.zip",2<<20)
        with zipfile.ZipFile(BytesIO(contract)) as z:
            oldraw=member(z,"OLD_GROUP_CHOICES.json",1<<20)
            freshraw=member(z,"NEW_WITNESSES_BEFORE_LP.private.json.gz",1<<20)
            meta=obj(member(z,"CONTRACT.json",1<<20))
        for name,b in (("OLD_GROUP_CHOICES.json",oldraw),
                       ("NEW_WITNESSES_BEFORE_LP.private.json.gz",freshraw)):
            need(same(b,p["original_binding"]["retained_gate_pins"][name]),
                 "same group identities used by fixed177 "+name)
        compiler=[v for v in meta["source_files"] if v["name"]=="compile_same_q147_rows.py"]
        need(len(compiler)==1 and same(data["identity/compile_same_q147_rows.py"],compiler[0]),
             "original compiler group-index/row interpretation")
        cases_obj=p["cases"];self.cases=cases_obj["cases"]
        need(cases_obj["Fresh6_read"] is False and len(self.cases)==177
             and len({x["case_id"] for x in self.cases})==177,"same exposed development worlds")
        need([x["source_group"] for x in self.cases]==["old33"]*33+
             ["fresh5_exposed16"]*16+["exposed128"]*128,"original case order")
        self.cases_compact=[]
        for ordinal,x in enumerate(self.cases):
            need(type(x["states"]) is int and x["states"]>0 and x["root"]==0,
                 "original finite state axis and root")
            self.cases_compact.append({k:x[k] for k in
                 ("case_id","source_group","world_index","root","states","world")}|
                 {"ordinal":ordinal})
        self.old_axis=[]
        for ordinal,x in enumerate(self.cases[:33]):
            need(x["world_index"]==ordinal,"old producer offset order")
            self.old_axis.extend((ordinal,state) for state in range(x["states"]))
        need(len(self.old_axis)==13452,"complete original global axis")
        self.old=obj(oldraw);need(len(self.old)==8202,"all old groups")
        seen=set()
        for gi,g in enumerate(self.old):
            budget("bind_original_old_memberships",gi)
            need(type(g["group"]) is int and g["members"] and
                 g["members"]==sorted(set(g["members"])),"old group metadata")
            for j in g["members"]:
                need(type(j) is int and 0<=j<13452 and j not in seen,"old unique global member")
                seen.add(j);add(count,"old_identity_memberships_bound")
        need(len(seen)==13452,"whole original old membership partition")
        decompressed=gzip.decompress(freshraw)
        need(len(decompressed)<=8<<20,"bounded fresh metadata")
        fresh=obj(decompressed);need(len(fresh)==4448,"all fresh canonical groups")
        self.fresh={};seen=set()
        for k,g in enumerate(fresh):
            budget("bind_original_fresh_memberships",k)
            gid=g["group_index"];members=g["members"]
            need(type(gid) is int and gid not in self.fresh and members and
                 members==[list(v) for v in sorted(set(map(tuple,members)))],
                 "canonical fresh group membership")
            for wi,state in members:
                need(type(wi) is int and 0<=wi<16 and type(state) is int
                     and 0<=state<self.cases[33+wi]["states"] and (wi,state) not in seen,
                     "fresh world/state partition")
                seen.add((wi,state));add(count,"fresh_identity_memberships_bound")
            self.fresh[gid]=g
        need(len(seen)==7140,"whole original fresh membership partition")
        self.source_pins={"cases":pin(raw["cases"]),"original_binding":pin(raw["original_binding"]),
          "support_contract":pin(data["identity/support_contract.py"]),
          "compile_same_q147_rows":pin(data["identity/compile_same_q147_rows.py"]),
          "old_groups":pin(oldraw),"fresh_groups":pin(freshraw)}

    def __call__(self,i):
        need(type(i) is int and 0<=i<18545,"original identity ordinal")
        add(self.count,"selected_row_identity_requests")
        if i>=18251:
            j=(i-18251)%147;lower=i<18251+147
            return {"role":"global_box","coordinate":j,"lower":lower,
                    "domain_source":"original inward F32 box; no assigned world"}
        if i>=13165:
            row=self.saved.new[i-13165];ordinal,case,state=row["state"]
            x=self.cases[ordinal]
            need(x["case_id"]==case and 0<=state<x["states"],"original new row case/state")
            return {"role":"new_root","ordinal":ordinal,"case_id":case,"state":state,
                    "target":row["target"],"opponent":row["opponent"],
                    "world_pin":{k:x["world"][k] for k in ("bytes","sha256")}}
        origin,original_row,gi,w,u=struct.unpack_from("<5i",self.saved.ids,20*i)
        need(origin in (0,1),"two inherited old active sources")
        key=(origin,gi)
        if key not in self.emitted:
            if origin==0:
                need(0<=gi<len(self.old),"old compiler center index")
                group=self.old[gi];members=[list(self.old_axis[j]) for j in group["members"]]
                original_group=group["group"]
            else:
                need(gi in self.fresh,"fresh compiler group index")
                group=self.fresh[gi];members=[[33+wi,state] for wi,state in group["members"]]
                original_group=gi
            context={"origin":origin,"group_index":gi,"original_group":original_group,
                     "members_as_original_case_ordinal_and_state":members,
                     "case_axis_file":"ORIGINAL_CASE_AXIS.json",
                     "membership_matches_original_producer":True,
                     "same_constraint_can_represent_multiple_states_or_worlds":True}
            self.emitted[key]=self.record_context(origin,gi,context)
            add(self.count,"selected_identity_groups_written")
            add(self.count,"selected_identity_group_members_written",len(members))
        return {"role":"old_original","origin":origin,"original_comparison_row":original_row,
          "group_index":gi,"witness":w,"competitor":u,
          "membership_context":self.emitted[key],
          "world_state_identity_is_alias_group_not_unique_canonical_guess":True}



