"""CB input and output word gates on the existing membership; no file/model imports."""
import hashlib,json,math,struct
from projection import need,PARENT,project_words,fword,identity_control_gate

WORLDS=tuple(f"{s}_{i:02d}" for s in ("iid","ood") for i in range(16))
TOTAL=15066
CLASSES=4986
MEMBERSHIP_SHA="d46ec1a9acf5eb62ebde174df21bb7ed50abf0364bbe2159fc3607a630a5621c"
CANDIDATE_MODES=("INPUT_ONLY","WEIGHTS_ONLY","PROJECTED_BELIEF")
def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)
def word(x):
    need(type(x) in (int,float) and math.isfinite(float(x)),"finite exact F64 key")
    y=float(x);need(type(x) is not int or int(y)==x,"exact integer key conversion")
    return struct.pack("<d",y)
def belief_key(public,state,parent_sha):
    info=[state["tick"],
      [[k,[word(v).hex() for v in public[k]]] for k in ("duration","drive","reliability")],
      word(public["prior_distance"]).hex(),
      [[h["observation_tick"],h["observation"],word(h["reliability"]).hex()]
       for h in state["history"]]]
    return canonical(["fit53-nongru-belief-information-v1",parent_sha,6,info]).encode()
def add_record(h,obj):
    b=canonical(obj).encode();h.update(struct.pack("<Q",len(b)));h.update(b)
class CBWordGate:
    """A complete gate before any of the three candidate-mode neural evaluations."""
    def __init__(self):
        self.classes={};self.members=[];self.member_index={};self.controls=set()
        self.ledger=hashlib.sha256();add_record(self.ledger,{"tag":"belief-information-membership-v1"})
        self.input_violations=[];self.sealed=False
        self.output_count={m:0 for m in CANDIDATE_MODES}
        self.output_ledger={m:hashlib.sha256() for m in CANDIDATE_MODES}
        self.output_references={m:{} for m in CANDIDATE_MODES}
        self.output_variations={m:{"hidden_words":0,"logit_words":0,"belief_words":0,
                                   "varying_classes":set()} for m in CANDIDATE_MODES}
    def add_input(self,world,row,public,state,raw):
        need(not self.sealed and world in WORLDS and type(row) is int and row>=0,
             "original unsealed input row")
        member=(world,row);need(member not in self.member_index and len(self.members)<TOTAL,
                               "unique bounded input membership")
        if self.members:
            previous=self.members[-1]["member"]
            need((world==previous[0] and row==previous[1]+1) or
                 (WORLDS.index(world)==WORLDS.index(previous[0])+1 and row==0),
                 "original complete world/state order")
        else:need(member==("iid_00",0),"original first world/state")
        key=belief_key(public,state,PARENT["sha256"]);projected=project_words(raw)
        rowref=self.classes.setdefault(key,{"ordinal":len(self.classes),"projected":projected,
                                           "first":member,"members":0})
        rowref["members"]+=1
        if rowref["projected"]!=projected:
            differences=[j for j in range(85) if rowref["projected"][j*8:(j+1)*8]!=projected[j*8:(j+1)*8]]
            self.input_violations.append({"first":rowref["first"],"member":member,
                                         "different_projected_coordinates":differences})
        add_record(self.ledger,[hashlib.sha256(key).hexdigest(),[world,row]])
        record={"member":member,"key":key,"raw_SHA256":hashlib.sha256(raw).hexdigest()}
        self.member_index[member]=len(self.members);self.members.append(record)
    def add_identity_control(self,world,row,result,old_q,old_belief,old_logit,old_h49):
        need(not self.sealed and (world,row) in self.member_index
             and (world,row) not in self.controls,"one original-head control per admitted input")
        rec=self.members[self.member_index[(world,row)]]
        need(hashlib.sha256(result["used_x85_words"]).hexdigest()==rec["raw_SHA256"],
             "identity control consumes the captured original input")
        gate=identity_control_gate(result,old_q,old_belief,old_logit,old_h49)
        self.controls.add((world,row));return gate
    def seal(self):
        need(not self.sealed and len(self.members)==TOTAL and len(self.classes)==CLASSES
             and len(self.controls)==TOTAL and self.members[-1]["member"][0]=="ood_15",
             "all original inputs, CB classes and identity controls complete")
        need(self.ledger.hexdigest()==MEMBERSHIP_SHA,"same original CB membership ledger")
        need(not self.input_violations,"same-CB projected input word equality failed")
        self.sealed=True
        return {"status":"ALL_INPUT_CB_AND_FORK_IDENTITY_GATES_PASS",
          "rows":TOTAL,"CB_classes":CLASSES,"membership_SHA256":MEMBERSHIP_SHA,
          "same_CB_projected_x85_words":True,"identity_control_rows":TOTAL,
          "identity_control_compared_words":TOTAL*57,"candidate_calls_before_gate":0}
    def add_output(self,mode,world,row,result):
        need(self.sealed and mode in CANDIDATE_MODES and result["mode"]==mode,
             "only post-admission fixed diagnostic or primary mode")
        pos=self.output_count[mode];need(pos<TOTAL,"fixed output count")
        ref=self.members[pos];need(ref["member"]==(world,row),"same output row order")
        cl=self.classes[ref["key"]]
        used=result["used_x85_words"]
        if mode=="WEIGHTS_ONLY":
            need(hashlib.sha256(used).hexdigest()==ref["raw_SHA256"],"weights-only raw input")
        else:need(used==cl["projected"],"candidate canonical projected input")
        h=result["hidden48_words"]
        need(type(h) is bytes and len(h)==48*8 and all(math.isfinite(x) for x in struct.unpack("<48d",h)),
             "complete actual branch hidden words")
        z,p=fword(result["logit"]),fword(result["belief"])
        need(0<=result["belief"]<=1,"candidate belief domain")
        got=(h,z,p);old=self.output_references[mode].setdefault(ref["key"],got)
        varying=False
        for index,name in enumerate(("hidden_words","logit_words","belief_words")):
            if old[index]!=got[index]:
                self.output_variations[mode][name]+=1;varying=True
        if varying:self.output_variations[mode]["varying_classes"].add(cl["ordinal"])
        add_record(self.output_ledger[mode],[[world,row],hashlib.sha256(used).hexdigest(),
            h.hex(),z.hex(),p.hex()])
        self.output_count[mode]+=1
    def finish(self):
        need(self.sealed and all(n==TOTAL for n in self.output_count.values()),
             "all fixed modes completed without selection")
        reports={}
        for mode in CANDIDATE_MODES:
            v=self.output_variations[mode]
            reports[mode]={"rows":self.output_count[mode],"classes":CLASSES,
                "hidden_word_varying_rows":v["hidden_words"],"logit_word_varying_rows":v["logit_words"],
                "belief_word_varying_rows":v["belief_words"],
                "varying_classes":len(v["varying_classes"]),
                "distinct_CB_hidden_word_vectors":len({x[0] for x in self.output_references[mode].values()}),
                "distinct_CB_logit_words":len({x[1] for x in self.output_references[mode].values()}),
                "distinct_CB_belief_words":len({x[2] for x in self.output_references[mode].values()}),
                "all_output_ledger_SHA256":self.output_ledger[mode].hexdigest(),
                "same_CB_word_invariance":not v["varying_classes"]}
        need(reports["PROJECTED_BELIEF"]["same_CB_word_invariance"],
             "primary actual hidden/logit/belief CB word gate failed")
        return {"status":"COMPLETE_FIXED_MODE_CB_WORD_AUDIT","modes":reports,
                "primary":"PROJECTED_BELIEF","diagnostics_cannot_replace_primary":True}
