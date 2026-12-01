"""DRAFT fixed GD147 semantic replay. No native model, new H/exp, training or search.
Integer RN49 on authenticated saved H; fixed KEEP terminal words; exact stored-law
candidate value and separate literal RN64 recurrence. Caller owns budget and journal.
"""
from fractions import Fraction
import ast, gzip, hashlib, io, json, math, struct, zipfile
import binary64_literal49 as rn
import exact_dag_certificate as exact
SIGN=1<<63
MASK=(1<<64)-1
EXP=0x7ff0000000000000
ONE=0x3ff0000000000000
TERMINAL=(0,4,5)

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def parsed(raw):
    def unique(items):
        out={}
        for k,v in items:
            if k in out: raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def reject(v): raise ValueError("nonfinite JSON constant")
    return json.loads(raw,object_pairs_hook=unique,parse_constant=reject)

def finite_key(w):
    if type(w) is not int or not 0<=w<=MASK or w&EXP==EXP:
        raise ValueError("finite F64 word")
    if w&~SIGN==0: return SIGN
    return (~w&MASK) if w&SIGN else w|SIGN

def float_word(x):
    if type(x) not in (int,float) or not math.isfinite(x): raise ValueError("finite stored number")
    w=struct.unpack("<Q",struct.pack("<d",x))[0]
    finite_key(w)
    return w

def pair(x):
    return {"numerator":str(x.numerator),"denominator":str(x.denominator)}

def unpair(x):
    if set(x)!={"numerator","denominator"}: raise ValueError("exact rational pair")
    a,b=int(x["numerator"]),int(x["denominator"])
    if b<=0: raise ValueError("positive denominator")
    y=Fraction(a,b)
    if pair(y)!=x: raise ValueError("canonical rational pair")
    return y

def unpack(raw,count,cap):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos=z.infolist()
        if len(infos)!=count or len({i.filename for i in infos})!=count or sum(i.file_size for i in infos)>cap:
            raise ValueError("complete archive dimensions")
        out={}
        for i in infos:
            if (i.is_dir() or i.flag_bits&1 or i.filename.startswith("/") or ".." in i.filename.split("/")
                or i.file_size>cap or i.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED)):
                raise ValueError("bounded ordinary ZIP member")
            out[i.filename]=z.read(i)
        return out

def member(items,spec):
    raw=items[spec["member"]]
    if pin(raw)!={k:spec[k] for k in ("bytes","sha256")}: raise ValueError("whole original member identity")
    return raw

def npy(raw,shape,dtype):
    if len(raw)<10 or raw[:6]!=b"\x93NUMPY": raise ValueError("NPY magic")
    version=tuple(raw[6:8])
    if version==(1,0): start,size,encoding=10,int.from_bytes(raw[8:10],"little"),"latin1"
    elif version in ((2,0),(3,0)) and len(raw)>=12:
        start,size=12,int.from_bytes(raw[8:12],"little")
        encoding="utf8" if version==(3,0) else "latin1"
    else: raise ValueError("NPY version")
    if not 0<size<=4096 or start+size>len(raw): raise ValueError("NPY header extent")
    header=raw[start:start+size]
    if not header.endswith(b"\n"): raise ValueError("NPY header newline")
    tree=ast.parse(header.decode(encoding).strip(),mode="eval")
    if not isinstance(tree.body,ast.Dict): raise ValueError("NPY dictionary")
    keys=[ast.literal_eval(k) for k in tree.body.keys]
    if len(keys)!=3 or set(keys)!={"descr","shape","fortran_order"}: raise ValueError("NPY unique keys")
    h=ast.literal_eval(tree)
    if (h["descr"]!=dtype or h["fortran_order"] is not False or type(h["shape"]) is not tuple
        or h["shape"]!=shape or any(type(d) is not int for d in h["shape"])):
        raise ValueError("NPY dtype/shape/order")
    length={"<f8":8,"|i1":1}[dtype]
    for d in shape: length*=d
    result=raw[start+size:]
    if len(result)!=length: raise ValueError("NPY payload extent")
    return result

def words(raw,budget,work,role):
    if len(raw)%8: raise ValueError("whole F64 word stream")
    result=[]
    for item in struct.iter_unpack("<Q",raw):
        finite_key(item[0]); result.append(item[0]); work["finite_words_admitted"]+=1
        if len(result)%4096==0: budget()
    work["word_tables_admitted"].append({"role":role,"words":len(result)})
    return result

def frame(raw,n,fixed,budget,work):
    names={"scores.npy","belief.npy","logits.npy"}
    if fixed: names|={"actions.npy","selected_target.npy"}
    items=unpack(raw,len(names),1<<20)
    if set(items)!=names: raise ValueError("fixed original frame layout")
    result={"scores":words(npy(items["scores.npy"],(n,6),"<f8"),budget,work,"FIXED48" if fixed else "KEEP")}
    if fixed:
        for name in ("actions","selected_target"):
            payload=npy(items[name+".npy"],(n,),"|i1")
            if any(x>=6 for x in payload): raise ValueError("complete action range")
            result[name]=list(payload)
    # The remaining original members were CRC-read, not numerically decoded.
    return result

def choose(scores,masks):
    if len(scores)!=6*len(masks): raise ValueError("complete score matrix")
    actions=[]
    for i,mask in enumerate(masks):
        if len(mask)!=6 or any(type(x) is not bool for x in mask) or not any(mask): raise ValueError("legal mask")
        keys=[finite_key(x) for x in scores[6*i:6*i+6]]
        actions.append(max((a for a in range(6) if mask[a]),key=lambda a:(keys[a],-a)))
    return actions

def support(checked,actions):
    _,order,initial,_,_,edges,_,_=checked
    reached={initial}
    for node in order:
        if node in reached and actions[node] not in TERMINAL:
            reached.update(after for p,after,_ in edges[node][actions[node]-1] if p>0)
    return reached

def exact_values(checked,actions,budget,work,emit):
    n,order,initial,_,terminal,edges,_,_=checked
    values=[Fraction(0) for _ in range(n)]
    work["exact_DPs_started"]+=1
    for node in reversed(order):
        budget(); action=actions[node]
        if action in TERMINAL: value=terminal[node][action]
        else:
            value=Fraction(0)
            for p,after,fee in edges[node][action-1]:
                value+=p*(values[after]-fee); work["exact_edge_terms"]+=1
        values[node]=value; work["exact_nodes_returned"]+=1
        emit({"kind":"exact_policy_value","node":node,"value":pair(value)})
    work["exact_DPs_completed"]+=1
    return values[initial]

def rounded_values(graph,actions,budget,work,emit):
    """Only the original ordered value recurrence, not ancillary PDI/occupancy/MSE gates."""
    values=[0]*len(actions); work["RN64_DPs_started"]+=1
    def op(kind,a,b):
        work["RN64_primitives_attempted"]+=1
        value=(rn.add_words if kind=="add" else rn.mul_words)(a,b)
        work["RN64_primitives_returned"]+=1
        return value
    for node in reversed(graph["order"]):
        budget(); action=actions[node]
        if action in TERMINAL: value=float_word(graph["terminal"][node][action])
        else:
            value=0
            for probability,after,fee in graph["edges"][node][action-1]:
                p=float_word(probability)
                if p&~SIGN:
                    difference=op("add",values[after],float_word(fee)^SIGN)
                    value=op("add",value,op("mul",p,difference))
        values[node]=value; work["RN64_nodes_returned"]+=1
        emit({"kind":"RN64_policy_value","node":node,"word_hex":format(value,"016x")})
    work["RN64_DPs_completed"]+=1
    return values[graph["initial"]]

def replay(package_raw,gd_raw,protocol,budget,emit,work):
    if work: raise ValueError("fresh counters")
    work.update(status="STARTED",finite_words_admitted=0,word_tables_admitted=[],
        worlds_started=0,worlds_completed=0,head_dots_started=0,head_dots_returned=0,head_rows_emitted=0,
        exact_DPs_started=0,exact_DPs_completed=0,exact_nodes_returned=0,exact_edge_terms=0,
        RN64_DPs_started=0,RN64_DPs_completed=0,RN64_nodes_returned=0,
        RN64_primitives_attempted=0,RN64_primitives_returned=0,
        current_world=None,current_row=None,current_channel=None,current_phase="inputs")
    if len(protocol["worlds"])!=32 or len({s["world_index"] for s in protocol["worlds"]})!=32:
        raise ValueError("exact32 fixed worlds")
    for role,raw in (("fixed48_package",package_raw),("GD128_archive",gd_raw)):
        budget()
        if pin(raw)!=protocol["whole_inputs"][role]: raise ValueError("whole input identity")
        emit({"kind":"input_authenticated","role":role,"pin":pin(raw)})
    package=unpack(package_raw,97,64<<20)
    gd=unpack(gd_raw,30,4<<20)
    bindings=protocol["members"]
    original_gd=parsed(member(gd,bindings["GD128_result"]))
    if original_gd["status"]!="COMPLETE": raise ValueError("original fixed128 complete")
    candidate_raw=member(gd,bindings["GD147"])
    if len(candidate_raw)!=1176: raise ValueError("one saved Q147")
    candidate=words(candidate_raw,budget,work,"GD147")
    q=[rn.prepare49(candidate[49*i:49*i+49]) for i in range(3)]
    emit({"kind":"fixed_candidate","pin":pin(candidate_raw),"words_hex":[format(x,"016x") for x in candidate],
          "original_inner_rejection_unchanged":True})
    archive=unpack(member(package,bindings["attainment_archive"]),protocol["archive_counts"]["attainment"],16<<20)
    manifest=parsed(archive["ARTIFACT_MEMBERS.json"])
    if set(archive)!=set(manifest)|{"ARTIFACT_MEMBERS.json"}: raise ValueError("complete attainment manifest")
    for name,expected in manifest.items():
        if pin(archive[name])!=expected: raise ValueError("original attainment member SHA")
    hidden_zip=unpack(member(package,bindings["hidden"]),1,16<<20)
    if set(hidden_zip)!={"H.npy"}: raise ValueError("single H member")
    hidden=words(npy(hidden_zip["H.npy"],(29215,49),"<f8"),budget,work,"H")
    for begin in range(0,len(hidden),49):
        if hidden[begin+48]!=ONE or any((x&~SIGN)>ONE for x in hidden[begin:begin+48]):
            raise ValueError("original tanh48/bias1 range")
        if begin%(49*1024)==0: budget()
    reports=[]
    for spec in protocol["worlds"]:
        budget(); index=spec["world_index"]
        work["worlds_started"]+=1
        work["current_world"],work["current_phase"]=index,"world_admission"
        raw=member(package,spec["graph"])
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream: plain=stream.read((8<<20)+1)
        if len(plain)>8<<20: raise ValueError("bounded complete graph JSON")
        graph=parsed(plain); n=len(graph["states"])
        keys=json.dumps(graph["keys"],sort_keys=True,separators=(",",":"),allow_nan=False).encode()
        if (not 0<n<=1000 or spec["row_end"]-spec["row_start"]!=n
            or not 0<=spec["row_start"]<spec["row_end"]<=29215
            or graph["state_order_sha256"]!=spec["state_order_sha256"]
            or hashlib.sha256(keys).hexdigest()!=spec["state_order_sha256"]):
            raise ValueError("H slice and complete state order")
        keep=frame(member(archive,spec["KEEP"]),n,False,budget,work)
        fixed=frame(member(archive,spec["FIXED48"]),n,True,budget,work)
        cert=parsed(member(archive,spec["attainment"]))
        preflight=parsed(member(archive,spec["preflight"]))
        graph_pin={k:spec["graph"][k] for k in ("bytes","sha256")}
        if (cert["world_index"]!=index or cert["graph_pin"]!=graph_pin or preflight["graph_pin"]!=graph_pin
            or not cert["selected_support_matches"] or not cert["exact_initial_value_equals_selected_target"]
            or not cert["fixed_terminal_words_equal"] or not preflight["full_six_score_words_equal"]
            or choose(fixed["scores"],graph["masks"])!=fixed["actions"]):
            raise ValueError("direct reference source/certificate binding")
        direct=unpair(cert["exact"]["new_initial_value"])
        if direct!=unpair(cert["exact"]["old_initial_value"]): raise ValueError("saved exact target attainment")
        for row in range(n):
            if any(keep["scores"][6*row+a]!=fixed["scores"][6*row+a] for a in TERMINAL):
                raise ValueError("common protected terminal words")
        scores=[]; work["current_phase"]="fixed_GD_RN49"
        for row in range(n):
            budget(); work["current_row"]=row
            begin=(spec["row_start"]+row)*49
            h=rn.prepare49(hidden[begin:begin+49]); raw3=[]
            for channel in range(3):
                work["current_channel"]=channel; work["head_dots_started"]+=1
                try: value=rn.dot49_prepared(h,q[channel])
                except rn.OracleError as exc:
                    emit({"kind":"RN49_failed_prefix","world":index,"row":row,"channel":channel,
                          "code":exc.code,"details":exc.details,"prefix":exc.prefix,
                          "previous_returned_channel_words_hex":[format(x,"016x") for x in raw3]})
                    raise
                raw3.append(value); work["head_dots_returned"]+=1
            six=[keep["scores"][6*row],*raw3,keep["scores"][6*row+4],keep["scores"][6*row+5]]
            scores.extend(six)
            emit({"kind":"candidate_row","world":index,"row":row,"scores_hex":[format(x,"016x") for x in six]})
            work["head_rows_emitted"]+=1
        actions=choose(scores,graph["masks"])
        checked=exact.validate(graph,fixed["selected_target"],actions)
        reached=support(checked,fixed["selected_target"])
        if sorted(reached)!=sorted(preflight["positive_support"]): raise ValueError("complete reference support")
        full_diff=[i for i in range(n) if actions[i]!=fixed["actions"][i]]
        support_diff=[i for i in sorted(reached) if actions[i]!=fixed["selected_target"][i]]
        emit({"kind":"candidate_actions","world":index,"actions":actions,"fixed48_actions":fixed["actions"],
              "selected_target":fixed["selected_target"],"full_difference_nodes":full_diff,
              "selected_support_difference_nodes":support_diff})
        work["current_phase"]="exact_candidate_DP"
        value=exact_values(checked,actions,budget,work,lambda record:emit(dict(record,world=index)))
        work["current_phase"]="RN64_candidate_DP"
        word=rounded_values(graph,actions,budget,work,lambda record:emit(dict(record,world=index)))
        report={"world_index":index,"states":n,"graph":graph_pin,
            "GD_exact_initial":pair(value),"FIXED48_saved_exact_initial":pair(direct),
            "GD_minus_FIXED48_exact":pair(value-direct),"exact_target_attained":value==direct,
            "RN64_GD_initial_word_hex":format(word,"016x"),
            "full_policy_differences":len(full_diff),"selected_support_differences":len(support_diff)}
        emit({"kind":"world_complete","report":report}); reports.append(report); work["worlds_completed"]+=1
    census={"worlds_completed":32,"head_dots_returned":43239,"head_rows_emitted":14413,
            "exact_DPs_completed":32,"exact_nodes_returned":14413,"RN64_DPs_completed":32,"RN64_nodes_returned":14413}
    if any(work[k]!=v for k,v in census.items()): raise ValueError("complete fixed32 census")
    budget()
    gdmean=sum((unpair(r["GD_exact_initial"]) for r in reports),Fraction(0))/32
    directmean=sum((unpair(r["FIXED48_saved_exact_initial"]) for r in reports),Fraction(0))/32
    work["status"]="COMPLETE_FIXED_ENDPOINT_SEMANTIC_REPLAY"
    result={"status":work["status"],"worlds":reports,"GD_mean_exact":pair(gdmean),
        "FIXED48_mean_exact":pair(directmean),"mean_delta_exact":pair(gdmean-directmean),
        "all32_exact_target_attained":all(r["exact_target_attained"] for r in reports),
        "successful_RN49_source_implied_multiplies":work["head_dots_returned"]*49,
        "successful_RN49_source_implied_adds":work["head_dots_returned"]*49,
        "actual_native_NumPy_or_Runtime_calls":0,"new_hidden_forward":0,"new_exp":0,
        "new_graph_or_optimal_DP":0,"new_optimizer_steps":0,"candidate_adjustment":False,
        "fresh_worlds":0,"added_to_Fresh5":False,"original_inner_R0_acceptance_changed":False,
        "full_value_graph_auxiliary_acceptance_executed":False,
        "quality_scope":"Fixed RN49 words on saved H and exact stored nonnegative DAG law; not unknown-law or native deployment qualification."}
    emit({"kind":"body_complete","result":result,"work":dict(work)})
    return result

