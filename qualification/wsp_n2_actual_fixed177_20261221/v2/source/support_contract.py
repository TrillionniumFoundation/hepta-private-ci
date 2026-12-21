"""Frozen case, saved-baseline and original structural predicates; no numerical work on import."""
from fractions import Fraction as F
from value_io import need, load_npz
LAWS=("independent","learned")
ARMS=("reference_r3","native_final","adam_final")
def hex_fraction(x):
    need(type(x) is list and len(x)==2 and all(type(v) is str for v in x),"saved hex rational pair")
    a,b=(int(v,16) for v in x);need(b>0,"positive denominator");return F(a,b)
def dict_fraction(x):return F(int(x["numerator_hex"],16),int(x["denominator_hex"],16))
class Support:
    def __init__(self,inp,cost):
        self.inp=inp;self.cost=cost
        obj=inp.obj("CASES_FROZEN.json");self.cases=obj["cases"]
        need(len(self.cases)==177 and len({r["case_id"] for r in self.cases})==177,"all fixed cases")
        need([r["source_group"] for r in self.cases]==["old33"]*33+["fresh5_exposed16"]*16+["exposed128"]*128,"original cohort order")
        need([sum(r["states"] for r in self.cases[a:b]) for a,b in ((0,33),(33,49),(49,177))]==[13452,7140,56392],"all saved extents")
        self.old_groups=inp.obj("retained_gates/OLD_GROUP_CHOICES.json")
        self.old_selected=inp.obj("retained_gates/OLD_SELECTED_TARGET.json")["selected"]
        self.new_witnesses=inp.obj("retained_gates/NEW_WITNESSES_BEFORE_LP.private.json.gz")
        self.new_selected=inp.obj("retained_gates/NEW_FIXED_TARGET.private.json")["selected"]
        need(len(self.old_groups)==8202 and len(self.new_witnesses)==4448,"full saved group axes")
        need((self.old_selected["group"],self.old_selected["action"])==(136,5),"same old selected group/action")
        need((self.new_selected["rank"],self.new_selected["world"],self.new_selected["state"],self.new_selected["target_action"])==(2,1,86,2),"same new selected target")
        self.old_membership=[None]*13452;ids=set()
        for g in self.old_groups:
            gid=g["group"];need(type(gid) is int and gid not in ids,"unique old group");ids.add(gid)
            need(g["safe"]==sorted(set(g["safe"])) and g["safe"] and set(g["safe"])<=set(g["legal"]),"saved old safety set")
            for j in g["members"]:
                need(type(j) is int and 0<=j<13452 and self.old_membership[j] is None,"old exact partition")
                self.old_membership[j]=g
        need(all(g is not None for g in self.old_membership),"complete old membership")
        self.old_offsets=[];off=0
        for r in self.cases[:33]:self.old_offsets.append(off);off+=r["states"]
        self.protected={int(g):int(a) for g,a in self.old_selected["protected_group_winners"]}
        self.forced={}
        for r in self.new_selected["required_groups"]:
            need(len(r["required_actions"])==1 and r["group_index"] not in self.forced,"one fixed forced action")
            self.forced[r["group_index"]]=r["required_actions"][0]
        need(len(self.forced)==5,"five original keys, not five worlds")
        self.new_membership={};new_ids=set()
        for g in self.new_witnesses:
            gid=g["group_index"];safe=g["safe_intersection"]
            need(gid not in new_ids and safe==sorted(set(safe)) and safe and set(safe)<=set(g["legal"]),"full new safety set")
            new_ids.add(gid)
            need((g["witness"] if g["forced_target_or_path"] else None)==self.forced.get(gid),"unchanged forced witnesses")
            for wi,j in g["members"]:
                need(type(wi) is int and type(j) is int and 0<=wi<16 and 0<=j<self.cases[33+wi]["states"] and (wi,j) not in self.new_membership,"new exact partition")
                self.new_membership[(wi,j)]=g
        need(len(self.new_membership)==7140 and set(self.forced)<=new_ids,"complete exposed16 membership")
        targets=inp.obj("retained_gates/ORIGINAL_REACHABLE_TARGETS.json.gz")
        chosen=[x for x in targets if (x["world"],x["state"],x["target_action"])==(1,86,2)]
        need(len(targets)==44 and len(chosen)==1,"exact saved selected path, no new ranking")
        self.new_path=chosen[0]
        cost["restored_old_membership_states"]=13452;cost["restored_new_membership_states"]=7140
        cost["restored_old_group_records"]=8202;cost["restored_new_witness_records"]=4448
    def raw_case(self,rec):
        raw=self.inp.obj(rec["world"]["name"]);n=rec["states"]
        need(set(raw)=={"masks","public","raw_laws","root","states"} and len(raw["states"])==len(raw["masks"])==n and raw["root"]==rec["root"]==0,"complete original raw case")
        need(raw["public"]["id"]==rec["public_id"] and set(raw["raw_laws"])==set(LAWS),"same public and raw law identities")
        need(all(type(r) is list and len(r)==6 and all(type(v) is bool for v in r) and any(r) for r in raw["masks"]),"all explicit legal masks")
        return raw
    def historical(self,np,rec,raw):
        if rec["cohort"]!="original49":return None
        n=rec["states"];masks=np.asarray(raw["masks"],dtype=bool);saved={}
        for role,arm in (("r3_forward","r3"),("f32_forward","f32_576")):
            keys=("q","actions","belief","logit","mass","bank")
            fresh=rec["source_group"]=="fresh5_exposed16"
            a=load_npz(np,self.inp.raw(rec["historical"][role]["name"]),keys+(("legal_masks",) if fresh else ()))
            shapes={"q":(n,6),"actions":(n,),"belief":(n,),"logit":(n,),"mass":(n,33),"bank":(n,9)}
            for k in keys:
                need(a[k].shape==shapes[k] and a[k].dtype.str==("<i8" if k=="actions" else "<f8") and np.isfinite(a[k]).all(),"saved finite forward shape/type "+k)
            if fresh:need(a["legal_masks"].dtype.str=="|b1" and np.array_equal(a["legal_masks"],masks),"saved legal masks")
            need(np.array_equal(np.where(masks,a["q"],-np.inf).argmax(axis=1),a["actions"]),"saved first-maximum actions")
            self.cost["historical_argmax_rows"]=self.cost.get("historical_argmax_rows",0)+n
            saved[arm]=a
        values={}
        if rec["source_group"]=="old33":
            vr3=self.inp.obj(rec["historical"]["r3_values"]["name"])
            vf32=self.inp.obj(rec["historical"]["f32_values"]["name"])
            vf64=self.inp.obj(rec["historical"]["f64_values"]["name"])
            for law in LAWS:
                values[law]={k:[F(x) for x in vr3[law][k]] for k in ("parent","reference","v1")}
                values[law].update(r3=[F(x) for x in vr3[law]["candidate"]],
                    f32_576=[F(x) for x in vf32[law]["candidate"]],
                    f64_326b=[F(x) for x in vf64[law]["candidate"]])
                need(values[law]["r3"]==values[law]["reference"],"same saved old reference and R3 values")
        else:
            v=self.inp.obj(rec["historical"]["all_values"]["name"])
            need(v["encoding"]=="signed numerator hex, positive denominator hex","original fresh value encoding")
            rename={"r3":"r3","f32_q147":"f32_576","accepted_lp":"f64_326b","parent":"parent","reference":"reference"}
            for law in LAWS:
                need(set(v["values"][law])==set(rename),"all saved fresh baselines")
                values[law]={rename[k]:[hex_fraction(x) for x in row] for k,row in v["values"][law].items()}
        need(all(len(v)==n for law in LAWS for v in values[law].values()),"all historical exact value extents")
        return {"forward":saved,"values":values}
    def structural(self,rec,actions):
        out={k:[] for k in ("old_unsafe","old_target","old_protected","fresh_unsafe","fresh_forced")}
        if rec["source_group"]=="old33":
            off=self.old_offsets[rec["world_index"]]
            for j,a in enumerate(actions):
                g=self.old_membership[off+j];gid=g["group"]
                if a not in g["safe"]:out["old_unsafe"].append([j,gid,a])
                if gid==self.old_selected["group"] and a!=self.old_selected["action"]:out["old_target"].append([j,gid,a])
                if gid in self.protected and a!=self.protected[gid]:out["old_protected"].append([j,gid,a])
        elif rec["source_group"]=="fresh5_exposed16":
            for j,a in enumerate(actions):
                g=self.new_membership[(rec["world_index"],j)];gid=g["group_index"]
                if a not in g["safe_intersection"]:out["fresh_unsafe"].append([j,gid,a])
                if gid in self.forced and a!=self.forced[gid]:out["fresh_forced"].append([j,gid,a])
        return {"violations":out,"counts":{k:len(v) for k,v in out.items()},"all_original_structural_predicates":not any(out.values()),"diagnostic_continues_on_finite_structural_failure":True}
    def paths(self,rec,laws,actions):
        rows=[]
        if rec["source_group"]=="old33" and rec["world_index"]==self.old_selected["first_entry_witness"]["world"]:
            lawname=self.old_selected["first_entry_witness"]["law"];law=laws[lawname]
            for e in self.old_selected["path"]:
                s,a,k=int(e["state"]),int(e["action"]),int(e["edge_index"])
                actual=law["edges"][s][a][k]
                need(actual==(F(e["probability"]),int(e["child"]),F(e["fee"])) and actual[0]>0,"original old positive path edge")
                rows.append({"law":lawname,"state":s,"action":a,"child":actual[1],"probability_exact":str(actual[0]),"retained":{arm:actions[arm][s]==a for arm in ARMS}})
        if rec["source_group"]=="fresh5_exposed16" and rec["world_index"]==1:
            for lawname in LAWS:
                product=F(1)
                path=self.new_path["laws"][lawname]["path_to_preserve"]
                need([(e["state"],e["action"],e["child"]) for e in path]==[(0,1,4),(4,1,12),(12,1,37),(37,1,86)],"original fixed four-edge path")
                for e in path:
                    s,a,ch=e["state"],e["action"],e["child"];p=dict_fraction(e["probability"])
                    need(p>0 and any(x==p and y==ch for x,y,_ in laws[lawname]["edges"][s][a]),"original fresh positive edge")
                    product*=p
                    rows.append({"law":lawname,"state":s,"action":a,"child":ch,"probability_exact":str(p),"retained":{arm:actions[arm][s]==a for arm in ARMS}})
                need(product==dict_fraction(self.new_path["laws"][lawname]["one_path_probability"]),"fixed path product identity")
        self.cost["retained_path_edge_identity_checks"]=self.cost.get("retained_path_edge_identity_checks",0)+len(rows)
        return rows

