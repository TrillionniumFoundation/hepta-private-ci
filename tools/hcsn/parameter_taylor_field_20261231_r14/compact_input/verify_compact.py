"""Independent saved-evidence verifier for the R14 compact ordinary data table."""
from fractions import Fraction as F
from pathlib import Path
import argparse,copy,hashlib,json,math,os,resource,struct,sys,time,traceback,uuid

FIELD_BYTES=6858811
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
PROOF_BYTES=2097
PROOF_SHA="9106aca4ab2041c538692e0e28c1a6ecdf6fc76a510825a01f3acf08dbcedbec"
PROOF_COMMIT="0228cd6c93ed20e04e308b8fbbef1cf8eaf877e2"
EXTRACTOR_SHA="de7d0e94ec97d6640a4f3e76d546a1f253d6fa9d36fc3b83783431776daafe7e"
MAX_TABLE_BYTES=2*1024**2
BASE=(.08,.02,.23,.6,.27,.01,1.,6.39,61.68)
ERR_KEYS=("coefficient_error","taylor_remainder","beta","node_error",
          "q_rounding","coefficient_norm","floating_error","total")

def need(ok,code):
    if not ok: raise ValueError(code)

def q(value):
    need(type(value) in (str,int,F),"Exact rational text or integer required")
    return F(value)

def finite_float(value):
    need(type(value) is float and math.isfinite(value),"Original binary64 type")
    return F.from_float(value)

def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            need(key not in result,"Duplicate JSON key")
            result[key]=value
        return result
    def bad(value): raise ValueError("Nonfinite JSON value")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def endpoints(pair):
    need(type(pair) is list and len(pair)==2,"Two interval endpoints")
    lo,hi=map(q,pair)
    need(lo<=hi,"Ordered interval")
    return lo,hi

def tally(record,name,amount=1):
    record["counts"][name]=record["counts"].get(name,0)+amount

def float_identity(original,ratio,bits,record):
    tally(record,"binary64_identity_attempts")
    value=finite_float(original)
    need(type(bits) is str and len(bits)==16 and bits==struct.pack("<d",original).hex(),
         "Original binary64 bytes changed")
    need(q(ratio)==value,"Exact binary64 rational changed")
    tally(record,"binary64_identities_completed")
    return value

def recomputed_errors(original,nodes,qvalues,record):
    tally(record,"bound_reconstruction_attempts")
    width=q(original["right"])-q(original["left"])
    p=[]
    for v in original["taylor_coefficients"]:
        tally(record,"taylor_values_read")
        p.append(finite_float(v))
    need(len(p)==21 and len(original["left_jet"])==21,"Original Taylor proof shape")
    coefficient_error=F(0)
    for k,(value,bounds) in enumerate(zip(p,original["left_jet"])):
        lo,hi=endpoints(bounds)
        coefficient_error+=max(abs(value-width**k*lo),abs(value-width**k*hi))
    lo,hi=endpoints(original["next_derivative"])
    remainder=width**21*max(abs(lo),abs(hi))
    beta=coefficient_error+remainder
    errors=[]
    for item,value in zip((original["left_node"],original["right_node"]),nodes):
        lo,hi=endpoints(item["inclusion"])
        error=max(abs(value-lo),abs(value-hi))
        need(q(item["error"])==error and error<=F(1,10**14),"Original node error")
        errors.append(error)
    qerror=sum((abs(qvalues[k]+sum(p[k+2:],F(0))) for k in range(19)),F(0))
    norm=sum(map(abs,nodes),F(0))+sum(map(abs,qvalues),F(0))
    floating=F(64,2**53-64)*(1+norm)+F(1,2**900)
    computed=dict(coefficient_error=coefficient_error,taylor_remainder=remainder,
        beta=beta,node_error=max(errors),q_rounding=qerror,coefficient_norm=norm,
        floating_error=floating,total=2*beta+max(errors)+qerror/4+floating)
    need(set(original["error_terms"])==set(ERR_KEYS),"Original eight error terms")
    need(computed=={key:q(value) for key,value in original["error_terms"].items()},
         "Original saved error identity")
    need(beta<=F(1,10**13) and norm<=2**32 and computed["total"]<=F(1,10**12),
         "Original full-domain error admission")
    tally(record,"bound_reconstructions_completed")
    return computed

def validate(original,table,proof,record,checkpoint):
    record["status"]="started"
    record["counts"]={}
    record["checks"]={}
    record["checks"]["frozen_header"]=False
    need(table["schema"]=="hepta.hcsn.fixed-hx-compact-pieces.v1"
        and table["status"]=="source_complete" and table["degree"]==20
        and table["domain"]==["0","16"] and table["patch_count"]==157
        and len(table["patches"])==157,"Compact header")
    need(table["source_FIELD"]==dict(bytes=FIELD_BYTES,sha256=FIELD_SHA,
        schema="hcsn.ideal_hx_uniform_field.v1"),"Original FIELD binding")
    need(table["saved_proof"]==dict(bytes=PROOF_BYTES,sha256=PROOF_SHA,
        commit=PROOF_COMMIT,execution_id=proof["execution_id"]),"Saved proof binding")
    need(table["extractor_source_sha256"]==EXTRACTOR_SHA,"Extractor source binding")
    need(table["admission"]==original["admission"] and original["admission"]["accepted"] is True,
         "Original admission unchanged")
    need(tuple(map(q,table["base_ratios"]))==tuple(map(q,original["base_ratios"]))
         ==tuple(F.from_float(x) for x in BASE),"Fixed exact BASE")
    need(q(table["delta_g"])==q(original["maximum_error"])==q(proof["maximum_error"])
         and 0<=q(table["delta_g"])<=F(1,10**12)
         and q(table["tolerance"])==F(1,10**12),"Original uniform delta unchanged")
    record["checks"]["frozen_header"]=True
    checkpoint()
    previous=F(0)
    previous_node=None
    maximum=F(0)
    record["checks"]["all_leaf_identities"]=False
    for index,(source,piece) in enumerate(zip(original["patches"],table["patches"])):
        tally(record,"leaf_attempts")
        record["current_leaf"]=dict(index=index,status="started")
        checkpoint()
        left,right=q(source["left"]),q(source["right"])
        need(source["status"]==piece["status"]=="accepted"
             and piece["index"]==index and piece["depth"]==source["depth"]
             and q(piece["left"])==left==previous and q(piece["right"])==right
             and 0<=left<right<=16 and right-left==F(16,1<<source["depth"])
             and (left/(right-left)).denominator==1,"Leaf order and dyadic geometry")
        values=[]
        for position,name in ((left,"left_node"),(right,"right_node")):
            old,new=source[name],piece[name]
            need(q(old["x"])==q(new["x"])==position,"Node location")
            value=float_identity(old["value"],new["value"],new["binary64_hex"],record)
            need(endpoints(new["inclusion"])==endpoints(old["inclusion"])
                 and q(new["error"])==q(old["error"]),"Node proof preserved")
            values.append(value)
        if previous_node is not None:
            need(previous_node==piece["left_node"],"Identical shared node")
        need(len(source["q_coefficients"])==len(piece["q_coefficients"])==len(piece["q_binary64_hex"])==19,
             "All original q values")
        qs=[float_identity(old,ratio,bits,record) for old,ratio,bits in
            zip(source["q_coefficients"],piece["q_coefficients"],piece["q_binary64_hex"])]
        need(len(qs)==19 and len(piece["coefficients"])==21,"Polynomial sizes")
        # Independent direct formula, not the extractor's two scatter-add updates.
        expected=[values[0],values[1]-values[0]+qs[0]]
        expected.extend(qs[k-1]-qs[k-2] for k in range(2,20))
        expected.append(-qs[18])
        for got,wanted in zip(piece["coefficients"],expected):
            tally(record,"coefficient_identity_attempts")
            need(q(got)==wanted,"Exact coefficient lift")
            tally(record,"coefficient_identities_completed")
        need(sum(map(q,piece["coefficients"]),F(0))==values[1],"Exact right endpoint")
        bounds=recomputed_errors(source,values,qs,record)
        need(set(piece["error_terms"])==set(ERR_KEYS),"Complete compact error terms")
        for key in ERR_KEYS:
            tally(record,"error_term_identity_attempts")
            need(q(piece["error_terms"][key])==bounds[key],"Compact error term preserved")
            tally(record,"error_term_identities_completed")
        maximum=max(maximum,bounds["total"])
        previous=right
        previous_node=piece["right_node"]
        tally(record,"leaves_completed")
        record["current_leaf"]["status"]="completed"
        checkpoint()
    need(previous==16 and maximum==q(table["delta_g"]),"Complete cover and actual maximum")
    record["checks"]["all_leaf_identities"]=True
    record["maximum_error"]=str(maximum)
    record["status"]="completed"
    checkpoint()

class Verification:
    def __init__(self,args):
        self.args=args
        self.started=time.monotonic()
        self.output=Path(args.output).resolve()
        need(not self.output.exists() and not self.output.with_suffix(".pending").exists(),
             "Prior verification exists: recover original identity")
        need(self.output.parent.is_dir(),"Existing persistent output parent")
        self.inputs=[]
        self.source=Path(__file__).resolve()
        self.source_sha=hashlib.sha256(self.source.read_bytes()).hexdigest()
        need(self.source_sha==args.source_sha256,"Frozen verifier source SHA")
        self.result=dict(schema="hepta.hcsn.r14.independent-compact-verification.v1",
            execution_id=str(uuid.uuid4()),status="started",accepted=False,checks={},inputs={},
            positive={},negative_controls=[],failures=[],postflight_failures=[],
            source_sha256_before=self.source_sha,qualified_for_science=False,
            new_financial_calls=0,new_interval_oracle_calls=0,new_ODE_solves=0,
            new_FIELD_builds=0,parameter_files_written=0,
            counts=dict(read_attempts=0,reads_completed=0,postflight_attempts=0,
                postflight_completed=0,validation_attempts=0,validations_completed=0,
                negative_attempts=0,negative_rejections=0))
        self.save()

    def save(self):
        raw=(json.dumps(self.result,indent=2,allow_nan=False)+"\n").encode()
        need(len(raw)<=256*1024,"Bounded verification receipt")
        pending=self.output.with_suffix(".pending")
        with pending.open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(pending,self.output)

    def checkpoint(self):
        self.save()
        if time.monotonic()-self.started>20:
            raise TimeoutError("Fixed twenty-second compact verification budget")

    def gate(self,name,condition):
        self.result["checks"][name]=bool(condition)
        self.checkpoint()
        need(condition,name)

    def read(self,path,label,maximum,expected_sha,exact_size=None):
        self.result["counts"]["read_attempts"]+=1
        self.result["current_read"]=dict(label=label,status="started")
        self.save()
        need(path.is_file() and not path.is_symlink(),"Regular immutable input")
        with path.open("rb") as f: raw=f.read(maximum+1)
        need(len(raw)<=maximum and (exact_size is None or len(raw)==exact_size),"Input byte limit")
        digest=hashlib.sha256(raw).hexdigest()
        need(type(expected_sha) is str and digest==expected_sha,"Input exact identity")
        self.inputs.append((path,len(raw),digest))
        self.result["inputs"][label]=dict(path=str(path),bytes=len(raw),sha256=digest)
        self.result["counts"]["reads_completed"]+=1
        self.result["current_read"]["status"]="completed"
        self.checkpoint()
        return raw

    def run(self):
        limits=resource.getrlimit(resource.RLIMIT_AS)
        self.gate("pre_enforced_resources",len(os.sched_getaffinity(0))==1
            and 0<limits[0]<=256*1024**2 and 0<limits[1]<=256*1024**2)
        self.result["resources"]=dict(affinity=sorted(os.sched_getaffinity(0)),AS=list(limits),
            internal_seconds=20,external_wall_required_seconds=25)
        field_raw=self.read(Path(self.args.field).resolve(),"full_FIELD",FIELD_BYTES,FIELD_SHA,FIELD_BYTES)
        proof_raw=self.read(Path(self.args.proof).resolve(),"saved_proof",PROOF_BYTES,PROOF_SHA,PROOF_BYTES)
        extracted_raw=self.read(Path(self.args.extraction_result).resolve(),"extraction_result",
            256*1024,self.args.extraction_result_sha256)
        source,proof,extracted=map(strict_json,(field_raw,proof_raw,extracted_raw))
        self.gate("original_proof_and_extraction_chain",
            source["status"]=="accepted" and source["degree"]==20
            and len(source["patches"])==157 and len(source["attempts"])==313
            and proof["accepted"] is True and proof["artifact_sha256"]["field"]==FIELD_SHA
            and proof["leaves"]==157 and proof["attempts_completed"]==313
            and proof["error_term_identities"]==2504 and proof["twelve_science_checks_retained"] is True
            and extracted["accepted"] is True and extracted["status"]=="completed"
            and len(extracted["checks"])==7 and all(v is True for v in extracted["checks"].values())
            and extracted["qualified_for_science"] is False
            and extracted["source_sha256_before"]==extracted["source_sha256_after"]==EXTRACTOR_SHA
            and extracted["inputs"]["full_FIELD"]["sha256"]==FIELD_SHA
            and extracted["inputs"]["saved_proof"]["sha256"]==PROOF_SHA)
        table_raw=self.read(Path(self.args.compact).resolve(),"compact",MAX_TABLE_BYTES,
            extracted["candidate_sha256"],extracted["candidate_bytes"])
        table=strict_json(table_raw)
        self.result["counts"]["validation_attempts"]+=1
        validate(source,table,proof,self.result["positive"],self.checkpoint)
        self.result["counts"]["validations_completed"]+=1
        counts=self.result["positive"]["counts"]
        self.gate("independent_157_leaf_proof_and_lift",
            self.result["positive"]["status"]=="completed" and all(self.result["positive"]["checks"].values())
            and counts["leaves_completed"]==counts["leaf_attempts"]==157
            and counts["bound_reconstruction_attempts"]==counts["bound_reconstructions_completed"]==157
            and counts["binary64_identity_attempts"]==counts["binary64_identities_completed"]==3297
            and counts["coefficient_identity_attempts"]==counts["coefficient_identities_completed"]==3297
            and counts["error_term_identity_attempts"]==counts["error_term_identities_completed"]==1256)

        names=("missing_last_leaf","node_bits","q_ratio","lifted_coefficient",
               "delta","error_total","source_identity","degree")
        for name in names:
            row=dict(name=name,status="started",rejected=False,validation={})
            self.result["negative_controls"].append(row)
            self.result["counts"]["negative_attempts"]+=1
            self.checkpoint()
            bad=copy.deepcopy(table)
            if name=="missing_last_leaf":
                bad["patches"].pop();row["mutation"]={"removed_leaf_index":156}
            elif name=="node_bits":
                bad["patches"][0]["left_node"]["binary64_hex"]="0000000000000000"
                row["mutation"]={"/patches/0/left_node/binary64_hex":"0000000000000000"}
            elif name=="q_ratio":
                value=str(q(bad["patches"][0]["q_coefficients"][0])+F(1,1000))
                bad["patches"][0]["q_coefficients"][0]=value
                row["mutation"]={"/patches/0/q_coefficients/0":value}
            elif name=="lifted_coefficient":
                value=str(q(bad["patches"][0]["coefficients"][10])+F(1,1000))
                bad["patches"][0]["coefficients"][10]=value
                row["mutation"]={"/patches/0/coefficients/10":value}
            elif name=="delta":
                bad["delta_g"]="0";row["mutation"]={"/delta_g":"0"}
            elif name=="error_total":
                bad["patches"][0]["error_terms"]["total"]="0"
                row["mutation"]={"/patches/0/error_terms/total":"0"}
            elif name=="source_identity":
                bad["source_FIELD"]["sha256"]="0"*64
                row["mutation"]={"/source_FIELD/sha256":"0"*64}
            else:
                bad["degree"]=19;row["mutation"]={"/degree":19}
            body=(json.dumps(bad,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
            row["mutated_bytes"]=len(body)
            row["mutated_sha256"]=hashlib.sha256(body).hexdigest()
            self.result["counts"]["validation_attempts"]+=1
            self.checkpoint()
            try:
                validate(source,bad,proof,row["validation"],self.checkpoint)
            except ValueError as error:
                row["status"]="rejected";row["rejected"]=True
                row["failure"]=dict(type=type(error).__name__,message=str(error))
                self.result["counts"]["negative_rejections"]+=1
            else:
                row["status"]="unexpected_acceptance"
                self.result["counts"]["validations_completed"]+=1
            self.checkpoint()
        self.gate("eight_fixed_representation_rejections",
            len(self.result["negative_controls"])==8
            and all(row["rejected"] is True for row in self.result["negative_controls"]))
        combined={}
        for counts in [self.result["positive"]["counts"]]+[
                row["validation"]["counts"] for row in self.result["negative_controls"]]:
            for key,value in counts.items(): combined[key]=combined.get(key,0)+value
        self.result["combined_validation_counts"]=combined
        self.gate("bounded_saved_arithmetic_work",
            combined["leaf_attempts"]<=161 and combined["leaves_completed"]==157
            and combined["bound_reconstruction_attempts"]<=158
            and combined["coefficient_identity_attempts"]<=3330
            and combined["binary64_identity_attempts"]<=3343
            and combined["error_term_identity_attempts"]<=1264)
        self.result["compact_identity"]=dict(bytes=len(table_raw),
            sha256=hashlib.sha256(table_raw).hexdigest(),delta_g=table["delta_g"],
            original_FIELD_sha256=FIELD_SHA,extractor_sha256=EXTRACTOR_SHA)
        self.result["status"]="completed"

    def finish(self):
        try:
            for path,size,digest in self.inputs:
                self.result["counts"]["postflight_attempts"]+=1
                self.save()
                with path.open("rb") as f: raw=f.read(size+1)
                need(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
                     "Input changed during verification")
                self.result["counts"]["postflight_completed"]+=1
            current=hashlib.sha256(self.source.read_bytes()).hexdigest()
            self.result["source_sha256_after"]=current
            expected=dict(read_attempts=4,reads_completed=4,postflight_attempts=4,postflight_completed=4,
                validation_attempts=9,validations_completed=1,negative_attempts=8,negative_rejections=8)
            self.result["checks"]["source_inputs_and_exact_attempt_counts"]=(
                current==self.source_sha==self.args.source_sha256 and self.result["counts"]==expected)
        except BaseException as error:
            self.result["checks"]["source_inputs_and_exact_attempt_counts"]=False
            self.result["postflight_failures"].append(dict(type=type(error).__name__,message=str(error)))
        elapsed=time.monotonic()-self.started
        self.result["seconds_before_final_write"]=elapsed
        usage=resource.getrusage(resource.RUSAGE_SELF)
        self.result["rusage"]=dict(user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
            maximum_rss_bytes=usage.ru_maxrss*1024)
        self.result["accepted"]=(self.result["status"]=="completed" and not self.result["failures"]
            and not self.result["postflight_failures"] and elapsed<=20
            and len(self.result["checks"])==6 and all(self.result["checks"].values()))
        self.result["qualified_for_science"]=self.result["accepted"]
        if not self.result["accepted"]: self.result["status"]="failed"
        self.save()
        return 0 if self.result["accepted"] else 2

def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    for name in ("field","proof","compact","extraction-result","extraction-result-sha256",
                 "output","source-sha256"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    job=Verification(args)
    try:
        job.run()
    except BaseException as error:
        job.result["status"]="failed"
        job.result["failures"].append(dict(type=type(error).__name__,message=str(error),
                                           traceback=traceback.format_exc()))
        job.save()
    return job.finish()

if __name__=="__main__":
    raise SystemExit(main())
