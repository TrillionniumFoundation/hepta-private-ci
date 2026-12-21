"""Read saved177 output bytes and the original49 value/path predicates."""
from pathlib import Path,PurePosixPath
from fractions import Fraction as F
import gzip,json
from value_io import need,checked_file
from support_contract import LAWS,ARMS,hex_fraction,dict_fraction

class SavedRun:
    def __init__(self,protocol,binding,cost):
        self.cost=cost;self.root=Path(protocol["old_execution_root"])/"work/scientific"
        old=protocol["prior177"]
        result=json.loads(checked_file(old["result"]));parent=json.loads(checked_file(old["parent"]))
        self.profile=json.loads(checked_file(old["profile"]))
        need(result["scientific_completed"] is True and result["status"]=="COMPLETE_DIAGNOSTIC_PREVIOUS_REJECTIONS_RETAINED","old scientific completion")
        need(parent["success"] is True and parent["scientific_completed"] is True and parent["child_exit_code"]==0
             and parent["collection_complete"] is True and not parent["timeout"] and not parent["errors"],"independent old parent terminal")
        need(parent["scientific_result"]["sha256"]==old["result"]["sha256"],"old parent/result binding")
        need(result["support_cases"]==177 and result["support_states"]==76984 and tuple(result["arms"])==ARMS
             and result["models"]==binding["models"] and result["runtime_denials_observed"]==[],"same completed cases and endpoints")
        self.pins={}
        for row in result["fully_completed_artifacts"]:
            n=row["path"];p=PurePosixPath(n)
            need(not p.is_absolute() and ".." not in p.parts and n not in self.pins,"original unique relative artifact")
            self.pins[n]={"path":str(self.root/n),"bytes":row["bytes"],"sha256":row["sha256"]}
        need(self.pins["NUMERIC_PROFILE_BEFORE.json"]==old["profile"],"original profile pin")
        self.meta={"result":old["result"],"parent":old["parent"],"previous_rejections_unchanged":True,
                   "old_Actor_calls":0,"old_DP_calls":0}
    def raw(self,name):
        need(name in self.pins,"complete original output member")
        return checked_file(self.pins[name])
    def case(self,np,ordinal,rec,masks):
        n=rec["states"];prefix="cases/%03d_%s"%(ordinal,rec["case_id"])
        actions={};values={law:{} for law in LAWS};r3_words=None;readpins=[]
        for arm in ARMS:
            name=prefix+"/"+arm+"_FORWARD.f64le";raw=self.raw(name)
            need(len(raw)==400*n,"complete original fifty-word records")
            readpins.append(self.pins[name]);self.cost["old_forward_files_read"]+=1
            self.cost["old_forward_bytes_bound"]+=len(raw)
            if arm=="reference_r3":r3_words=np.frombuffer(raw,dtype="<u8").reshape(n,50)
            name=prefix+"/"+arm+"_ACTIONS.u8";a=list(self.raw(name))
            need(len(a)==n and all(0<=v<6 and masks[j][v] for j,v in enumerate(a)),"original full legal actions")
            actions[arm]=a;readpins.append(self.pins[name]);self.cost["old_action_rows_read"]+=n
            for law in LAWS:
                name=prefix+"/"+arm+"_"+law+"_VALUES.json.gz"
                obj=json.loads(gzip.decompress(self.raw(name)))
                need(obj["case_id"]==rec["case_id"] and obj["root"]==rec["root"]
                     and obj["arm"]==arm and obj["law"]==law,"original exact value semantic identity")
                need(len(obj["values_exact"])==n,"complete old value extent")
                values[law][arm]=[F(x) for x in obj["values_exact"]]
                self.cost["old_exact_value_fraction_parses"]+=n;readpins.append(self.pins[name])
        need(r3_words is not None,"saved R3 forward")
        return {"actions":actions,"values":values,"r3_words":r3_words,"pins":readpins}

def historical_values_only(inp,rec,cost):
    if rec["cohort"]!="original49":return None
    result={}
    if rec["source_group"]=="old33":
        vr=inp.obj(rec["historical"]["r3_values"]["name"]);vf=inp.obj(rec["historical"]["f32_values"]["name"])
        for law in LAWS:
            result[law]={"r3":[F(x) for x in vr[law]["candidate"]],
                        "f32_576":[F(x) for x in vf[law]["candidate"]],
                        "reference":[F(x) for x in vr[law]["reference"]]}
            need(result[law]["r3"]==result[law]["reference"],"original R3/reference identity")
    else:
        obj=inp.obj(rec["historical"]["all_values"]["name"])
        need(obj["encoding"]=="signed numerator hex, positive denominator hex","original exposed16 encoding")
        for law in LAWS:
            result[law]={"r3":[hex_fraction(x) for x in obj["values"][law]["r3"]],
                        "f32_576":[hex_fraction(x) for x in obj["values"][law]["f32_q147"]]}
    need(all(len(v)==rec["states"] for d in result.values() for v in d.values()),"complete historical value extent")
    cost["historical49_value_fraction_parses"]+=sum(len(v) for d in result.values() for v in d.values())
    return result

def candidate_paths(support,rec,laws,actions,cost):
    rows=[]
    if rec["source_group"]=="old33" and rec["world_index"]==support.old_selected["first_entry_witness"]["world"]:
        lawname=support.old_selected["first_entry_witness"]["law"];law=laws[lawname]
        for e in support.old_selected["path"]:
            s,a,k=int(e["state"]),int(e["action"]),int(e["edge_index"]);actual=law["edges"][s][a][k]
            need(actual==(F(e["probability"]),int(e["child"]),F(e["fee"])) and actual[0]>0,"original old positive path")
            rows.append({"law":lawname,"state":s,"action":a,"child":actual[1],
                         "probability_exact":str(actual[0]),"candidate_retained":actions[s]==a})
    if rec["source_group"]=="fresh5_exposed16" and rec["world_index"]==1:
        for lawname in LAWS:
            product=F(1);path=support.new_path["laws"][lawname]["path_to_preserve"]
            need([(e["state"],e["action"],e["child"]) for e in path]==[(0,1,4),(4,1,12),(12,1,37),(37,1,86)],"same fixed four-edge path")
            for e in path:
                s,a,ch=e["state"],e["action"],e["child"];p=dict_fraction(e["probability"])
                need(p>0 and any(x==p and y==ch for x,y,_ in laws[lawname]["edges"][s][a]),"original fresh positive edge")
                product*=p
                rows.append({"law":lawname,"state":s,"action":a,"child":ch,"probability_exact":str(p),"candidate_retained":actions[s]==a})
            need(product==dict_fraction(support.new_path["laws"][lawname]["one_path_probability"]),"original fixed path product")
    cost["retained_path_edge_identity_checks"]+=len(rows)
    return rows

def original49_predicates(support,details):
    rows=details[:49];need(len(rows)==49,"all49 complete")
    old=support.old_selected["first_entry_witness"]
    flags={
      "all_old_safe":all(x["structural"]["counts"]["old_unsafe"]==0 for x in rows),
      "old_target":all(x["structural"]["counts"]["old_target"]==0 for x in rows),
      "old_protected":all(x["structural"]["counts"]["old_protected"]==0 for x in rows),
      "all_exposed16_alias_safe":all(x["structural"]["counts"]["fresh_unsafe"]==0 for x in rows),
      "five_fixed_target_path_keys":all(x["structural"]["counts"]["fresh_forced"]==0 for x in rows),
      "all_original_paths_retained":all(e["candidate_retained"] for x in rows for e in x["paths"]),
      "all49_states_vs_saved_R3_nondecreasing":all(x["historical_values"][law]["r3"]["negative"]==0 for x in rows for law in LAWS),
      "all49_states_vs_saved_576_nondecreasing":all(x["historical_values"][law]["f32_576"]["negative"]==0 for x in rows for law in LAWS),
      "old33_reference_nondecreasing":all(x["historical_values"][law]["reference"]["negative"]==0 for x in rows[:33] for law in LAWS),
      "old_selected_root_law_strict":F(rows[old["world"]]["historical_values"][old["law"]]["r3"]["root_delta_exact"])>0,
      "fresh_world1_both_laws_strict_vs_R3_and576":all(F(rows[34]["historical_values"][law][b]["root_delta_exact"])>0 for law in LAWS for b in ("r3","f32_576"))}
    return {"original49_predicates_observed":flags,"all_value_and_structure_predicates":all(flags.values()),
            "upstream_original46686_result_reclassified":False,"new_deployment_admission":False}

