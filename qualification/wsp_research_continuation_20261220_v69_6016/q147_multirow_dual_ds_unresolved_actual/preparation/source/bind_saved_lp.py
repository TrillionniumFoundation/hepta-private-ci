"""SOURCE_ONLY. Bind retained joint rows; no model/COMMON compiler import."""
import hashlib,json,struct,zipfile
from io import BytesIO
from fractions import Fraction as F
import obstruction_codec as codec
from opposed_rows import Row
BASE=18251
ONE=0x3ff0000000000000
SIGN=1<<63
ABS=SIGN-1
PRODUCER="wsp601614-six-root-Q147-joint-robust-lp-20261221-v1"
def need(v,msg):
    if not v:raise ValueError(msg)
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def same(raw,p):return pin(raw)=={k:p[k] for k in ("bytes","sha256")}
def add(c,k,n=1):c[k]=c.get(k,0)+n

class SavedRows:
    def __init__(self,data,expected,budget,count):
        self.data=data;self.count=count;self.budget=budget;self.cache_index=None
        need(set(data)==set(expected["inputs"]),"all frozen input roles")
        for name,raw in data.items():
            need(same(raw,expected["inputs"][name]),"whole bound input "+name)
            add(count,"source_input_files");add(count,"source_input_bytes",len(raw))
        self.result=self.obj("scientific/RESULT.json")
        entry=self.obj("scientific/ENTRY_RESULT.json")
        proc=self.obj("producer/PROCESS_RECEIPT.json")
        proto=self.obj("producer/PROTOCOL_FROZEN.json")
        env=self.obj("producer/LOCAL_ENVELOPE_FROZEN.json")
        need(proc["scientific_key"]==proto["key"]==self.result["key"]==entry["key"]==PRODUCER,"same completed producer")
        need(proc["overall_passed"] and proc["scientific_completed"] and proc["collection_complete"]
             and proc["full_scientific_manifest_verified"] and proc["ending_source_readback_passed"]
             and not proc["timeout"] and not proc["unknown_launch_outcome"] and not proc["errors"],"actual producer process qualification")
        need(self.result["scientific_completed"] and not self.result["errors"]
             and not self.result["denied_events"] and entry["scientific_completed"]
             and entry["entry_exit_code"]==0,"actual result qualification")
        need(same(data["scientific/RESULT.json"],entry["result"])
             and same(data["producer/PROTOCOL_FROZEN.json"],env["protocol"])
             and same(data["producer/run_lp.py"],proto["worker"]),"producer entry/protocol/worker chain")
        for name in ("joint_robust_rows","joint_single_lp","load_shared_problem","shared_q147_codec","compile_action_rows"):
            need(same(data["producer_source/"+name+".py"],proto["sources"][name]),"exact source interpreting original row "+name)
        counts=self.result["counts"]
        need(counts["joint_rows_constructed"]==18251 and counts["solver_calls_started"]==counts["solver_calls_returned"]==1
             and counts["candidate_freeze_started"]==0 and self.result["report"]["status"]=="NO_FINITE_COMPLETE_SOLE_LP_ENDPOINT","fixed original numerical result")
        solver=self.obj("scientific/SOLVER_RETURN_ORIGINAL.json")["fields"]
        need(solver["status"]==2 and solver["nit"]==855 and solver["x"] is None
             and solver["ineqlin"]["marginals"] is None,"no saved multiplier fabricated")
        retained={x["relative_path"]:x for x in proc["retained_outputs"]}
        index=self.obj("scientific/OUTPUT_INDEX.json")
        need(same(data["scientific/OUTPUT_INDEX.json"],self.result["output_index"]),"full producer output index")
        indexed={x["name"]:x for x in index["files"]}
        for name,raw in data.items():
            if not name.startswith("scientific/"):continue
            need(name in retained and same(raw,retained[name]),"actual retained producer file "+name)
            base=name[11:]
            if base not in ("RESULT.json","ENTRY_RESULT.json","OUTPUT_INDEX.json"):
                need(base in indexed and indexed[base]["complete"] and indexed[base]["fsync_completed"]
                     and same(raw,indexed[base]),"scientific index binding "+base)
        review=self.obj("producer/COMPLETE_BYTE_REVIEW.json")
        need(review["all_actual_members_and_bytes_verified"] and review["archive"]==proc["output_archive"]
             and same(data["producer/PROCESS_RECEIPT.json"],review["process"]),"completed whole-byte retention")
        common=[v for v in proto["inputs"].values() if v["path"].endswith("/COMMON_REST.zip")]
        need(len(common)==1 and same(data["common/COMMON_REST.zip"],common[0]),"same original common packet")
        with zipfile.ZipFile(BytesIO(data["common/COMMON_REST.zip"])) as z:
            need(len(z.infolist())==8 and len(z.namelist())==len(set(z.namelist())),"exact common packet members")
            contract=z.read("original/SHARED_EXACT_CONTRACT.zip")
            self.ids=z.read("original/SHARED_ROW_IDENTITIES.i32le")
        need(pin(contract)==expected["original_contract"] and pin(self.ids)==expected["original_identities"],"whole original contract and identities")
        names={"EXACT_VALUES.rationals","CONTRACT.json","OLD_GROUP_CHOICES.json","COMMON_COMPILE_RESULT.json",
               "NEW_WITNESSES_BEFORE_LP.private.json.gz","NEW_FIXED_TARGET.private.json","OLD_SELECTED_TARGET.json"}
        with zipfile.ZipFile(BytesIO(contract)) as z:
            need(set(z.namelist())==names and len(z.infolist())==7,"original exact contract members")
            self.scalar=z.read("EXACT_VALUES.rationals");meta_raw=z.read("CONTRACT.json")
        need(pin(self.scalar)==expected["original_scalar_member"] and pin(meta_raw)==expected["contract_metadata"],"complete exact original RHS source")
        meta=json.loads(meta_raw)
        need(meta["schema"]=="hepta.q147.compiled-exact-contract.v1"
             and meta["rational_ranges"]==expected["rational_ranges"]
             and meta["rational_ranges"]["active_original_rhs"]==[0,13165]
             and len(self.ids)==263300,"active RHS prefix and five-word identities")
        self.offsets=codec.index_original_records(self.scalar,count)
        self.joint=self.page_rows(self.obj("scientific/JOINT_ROBUST_ROWS_INDEX.json"))
        self.new=self.page_rows(self.obj("scientific/NEW_COMPARISON_ROWS_INDEX.json"))
        self.domain=self.page_rows(self.obj("scientific/ORIGINAL_DOMAIN_RESULT.json")["rows"])
        need((len(self.joint),len(self.new),len(self.domain))==(18251,5086,147),"whole saved row axes")
        fixed=self.obj("scientific/ORIGINAL_FIXED_SCALAR_PREDICATES.json")
        identity=self.obj("scientific/PRE_SOLVER_NON_Q_IDENTITY.json")
        need(fixed["all_saved_scalar_predicates_passed"] and identity["all_non_Q_fields_equal"]
             and identity["B49_F32_rounding_calls"]==0,"producer fixed scalar/non-Q evidence, no recomputation")
        self.problem=self.obj("scientific/JOINT_LP_ACTUAL_PROBLEM.json")
        need(self.problem["rows"]==18251 and self.problem["columns"]==148
             and self.problem["old_original_active_rows"]==13165 and self.problem["new_comparison_rows"]==5086
             and self.problem["new_strict_tau_rows"]==2506,"same actual problem roles")
        cursor=0
        for p in self.problem["matrix_pages"]:
            need(p["first"]==cursor and p["last"]==min(cursor+256,BASE),"fixed complete logical page")
            n=p["last"]-cursor
            self.check_array(p["A"],[n,148]);self.check_array(p["b"],[n])
            cursor=p["last"]
        need(cursor==BASE and len(self.problem["matrix_pages"])==72,"all matrix pages")
        self.check_array(self.problem["bounds"],[148,2])
        self.check_array(self.problem["objective"],[148])
        self.bounds=self.array_bytes(self.problem["bounds"])
        need(self.bounds[-16:]==struct.pack("<QQ",0,ONE),"exact tau domain0..1")
        for j,d in enumerate(self.domain):
            need(d["coordinate"]==j and not d["COMMON_reserve_bounds_used_for_proposal"],"all original directed coordinates")
            lo,hi=struct.unpack_from("<2Q",self.bounds,16*j)
            need(lo==int(d["lower_F64_word"],16) and hi==int(d["upper_F64_word"],16),"original box source words, not historical reserve bounds")
        add(count,"bound_word_identity_checks",296)
        self.report={"producer_key":PRODUCER,"original_active_RHS_prefix":13165,
            "saved_joint_rows":18251,"box_rows":294,"old_fixed_scalar_checks_repeated":0,
            "model_or_H_decodes":0,"new_solver_or_DP":0,"saved_marginals":None}
    def obj(self,name):return json.loads(self.data[name])
    def page_rows(self,index):
        out=[]
        for p in index["parts"]:
            raw=self.data["scientific/"+p["name"]];lines=raw.splitlines(keepends=True)
            need(same(raw,p) and p["complete"] and p["fsync_completed"] and p["first_row"]==len(out),"complete page origin")
            need(len(lines)==p["completed_row_writes"] and len(lines)<=index["page_rows_max"]
                 and len(raw)<=index["page_bytes_max"]
                 and all(v.endswith(b"\n") and len(v)<=index["row_bytes_max"] for v in lines),"bounded full page")
            out.extend(json.loads(v) for v in lines);add(self.count,"saved_JSONL_rows_parsed",len(lines))
        need(len(out)==index["rows"],"whole page row count")
        return out
    def check_array(self,item,shape):
        n=8
        for x in shape:n*=x
        need(item["dtype"]=="<f8" and item["shape"]==shape and item["bytes"]==n,"same raw array role")
        need(sum(x["bytes"] for x in item["parts"])==n,"full array parts")
        for p in item["parts"]:
            raw=self.data["scientific/"+p["name"]]
            need(same(raw,p) and p["complete"] and p["fsync_completed"],"actual raw array bytes")
    def array_bytes(self,item):return b"".join(self.data["scientific/"+x["name"]] for x in item["parts"])

    def raw_row(self,i):
        need(type(i) is int and 0<=i<18545,"fixed row access")
        add(self.count,"raw_source_row_reads")
        if i>=BASE:
            k=i-BASE;lower=k<147;j=k if lower else k-147
            word=self.bounds[16*j+(0 if lower else 8):16*j+(8 if lower else 16)]
            return {"ordinal":i,"kind":"box","coordinate":j,"lower":lower,
                    "bound_F64_LE":word,"domain_record":self.domain[j],
                    "identity":("box_lower" if lower else "box_upper",j)}
        page=i//256
        if self.cache_index!=page:
            p=self.problem["matrix_pages"][page]
            self.cache_A=self.array_bytes(p["A"]);self.cache_b=self.array_bytes(p["b"])
            self.cache_index=page;add(self.count,"matrix_page_cache_loads")
        offset=i%256
        A=self.cache_A[offset*1184:(offset+1)*1184]
        b=self.cache_b[offset*8:(offset+1)*8]
        need(len(A)==1184 and len(b)==8,"complete actual scalar row")
        m=self.joint[i]
        if i<13165:
            identity=struct.unpack_from("<5i",self.ids,20*i)
            add(self.count,"old_identity_i32_words",5)
            need(m["family"]=="old_original" and m["source_identity"]==[i]+list(identity)
                 and not m["tau_on_new_strict"],"original active row mapping and margin role")
            a,z=self.offsets[i]
            original={"kind":"binary_original","record":self.scalar[a:z]}
            strict=False
        else:
            k=i-13165;n=self.new[k]
            need(m["family"]=="new_root" and m["source_identity"]==[k]+n["state"]+[n["target"],n["opponent"]]
                 and m["tau_on_new_strict"]==n["strict"] and type(n["strict"]) is bool,"original new target identity and tie")
            original={"kind":"new_dyadic","record":n["rhs_dyadic"]}
            strict=n["strict"]
        need(m["original_rhs_unchanged"] and m["upper_RHS_is_conservative"],"producer RHS role")
        return {"ordinal":i,"kind":"saved","matrix_148_F64_LE":A,"negative_numeric_RHS_F64_LE":b,
                "original":original,"reserve_record":m,"original_strict":strict,
                "identity":(m["family"],)+tuple(m["source_identity"])}
    def decode_row(self,i):
        raw=self.raw_row(i)
        if raw["kind"]=="box":
            j=raw["coordinate"];v=codec.f64_word(int.from_bytes(raw["bound_F64_LE"],"little"),self.count,"box_RHS_word_decodes")
            rhs=v if raw["lower"] else -v
            words=[0]*147;words[j]=ONE if raw["lower"] else ONE|SIGN
            add(self.count,"box_unit_normal_words_generated",147)
            return Row(i,raw["identity"],struct.pack("<147Q",*words),rhs,F(0),rhs,False)
        words=struct.unpack("<148Q",raw["matrix_148_F64_LE"])
        strict=raw["original_strict"]
        need(words[-1]==(ONE if strict else 0),"actual tau coefficient, excluded from147 normal")
        add(self.count,"tau_coefficient_word_checks")
        normal=struct.pack("<147Q",*(0 if not(w&ABS) else w^SIGN for w in words[:147]))
        add(self.count,"matrix_Q_words_sign_or_zero_copies",147)
        bword=int.from_bytes(raw["negative_numeric_RHS_F64_LE"],"little")
        c=-codec.f64_word(bword,self.count,"actual_numeric_RHS_word_decodes")
        m=raw["reserve_record"]
        upper=int.from_bytes(bytes.fromhex(m["upper_guarded_RHS_F64_LE"]),"little")
        expected=0 if not(bword&ABS) else bword^SIGN
        need(upper==expected,"actual solver RHS exactly equals retained upper bound")
        original=raw["original"]
        b=codec.original_record(original["record"],self.count) if original["kind"]=="binary_original" else codec.dyadic(original["record"],self.count)
        e=codec.reserve(m,self.count)
        return Row(i,raw["identity"],normal,b,e,c,strict)
    def rows(self):
        for i in range(18545):
            self.budget("decode_saved_row",i)
            yield self.decode_row(i)
