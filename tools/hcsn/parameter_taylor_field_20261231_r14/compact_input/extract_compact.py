"""Extract an exact ordinary data table from one frozen full FIELD; no oracle."""
from fractions import Fraction as Q
from pathlib import Path
import argparse,hashlib,json,math,os,resource,struct,sys,time,traceback,uuid

FIELD_BYTES=6858811
FIELD_SHA="46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
PROOF_BYTES=2097
PROOF_SHA="9106aca4ab2041c538692e0e28c1a6ecdf6fc76a510825a01f3acf08dbcedbec"
PROOF_COMMIT="0228cd6c93ed20e04e308b8fbbef1cf8eaf877e2"
MAX_TABLE_BYTES=2*1024**2
ERROR_KEYS=("coefficient_error","taylor_remainder","beta","node_error",
            "q_rounding","coefficient_norm","floating_error","total")
BASE=(.08,.02,.23,.6,.27,.01,1.,6.39,61.68)

def require(value,message):
    if not value: raise ValueError(message)

def rational(value):
    require(type(value) in (str,int,float,Q),"Native finite rational input required")
    if type(value) is float:
        require(math.isfinite(value),"Nonfinite stored float")
        return Q.from_float(value)
    return Q(value)

def native_float(value):
    require(type(value) is float and math.isfinite(value),"Frozen native binary64 required")
    return value

def parse(raw):
    def pairs(items):
        value={}
        for k,v in items:
            require(k not in value,"Duplicate JSON key")
            value[k]=v
        return value
    def bad(value): raise ValueError("Nonfinite JSON constant: "+value)
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=bad)

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def node(item,position):
    value=native_float(item["value"])
    bounds=tuple(map(rational,item["inclusion"]))
    error=rational(item["error"])
    require(rational(item["x"])==position and len(bounds)==2 and bounds[0]<=bounds[1],
            "Node position/inclusion")
    actual=Q.from_float(value)
    require(error==max(abs(actual-bounds[0]),abs(actual-bounds[1])) and error<=Q(1,10**14),
            "Node stored-error identity")
    return dict(x=str(position),value=str(actual),binary64_hex=struct.pack("<d",value).hex(),
                inclusion=list(map(str,bounds)),error=str(error))

def lifted_patch(row,index,counters):
    left,right=map(rational,(row["left"],row["right"]))
    width=right-left
    require(row["status"]=="accepted" and 0<=left<right<=16
            and type(row["depth"]) is int and 0<=row["depth"]<=12
            and width==Q(16,1<<row["depth"]) and (left/width).denominator==1,
            "Frozen accepted dyadic patch")
    left_node,right_node=node(row["left_node"],left),node(row["right_node"],right)
    rawq=row["q_coefficients"]
    require(type(rawq) is list and len(rawq)==19,"Nineteen original q coefficients")
    q=[Q.from_float(native_float(v)) for v in rawq]
    coefficients=[Q(0)]*21
    coefficients[0]=rational(left_node["value"])
    coefficients[1]=rational(right_node["value"])-coefficients[0]
    for j,value in enumerate(q):
        counters["lift_addition_attempts"]+=1
        coefficients[j+1]+=value
        counters["lift_additions_completed"]+=1
        counters["lift_addition_attempts"]+=1
        coefficients[j+2]-=value
        counters["lift_additions_completed"]+=1
    require(sum(coefficients,Q(0))==rational(right_node["value"]),"Exact endpoint lift")
    require(set(row["error_terms"])==set(ERROR_KEYS),"All eight original error terms")
    errors={key:rational(row["error_terms"][key]) for key in ERROR_KEYS}
    require(all(value>=0 for value in errors.values())
            and errors["beta"]<=Q(1,10**13) and errors["node_error"]<=Q(1,10**14)
            and errors["coefficient_norm"]<=2**32 and errors["total"]<=Q(1,10**12),
            "Inherited full-domain error gates")
    return dict(index=index,status="accepted",depth=row["depth"],left=str(left),right=str(right),
        left_node=left_node,right_node=right_node,q_coefficients=list(map(str,q)),
        q_binary64_hex=[struct.pack("<d",v).hex() for v in rawq],
        coefficients=list(map(str,coefficients)),
        error_terms={key:str(value) for key,value in errors.items()})

class Extractor:
    def __init__(self,args):
        self.args=args
        self.started=time.monotonic()
        self.output=Path(args.output).resolve()
        require(not self.output.exists(),"Output already exists: recover original extraction")
        self.output.mkdir(parents=True)
        self.sources=[]
        self.result=dict(schema="hepta.hcsn.r14.compact-extraction-receipt.v1",
            request_id="hcsn-r14-compact-input-20261231-v1",
            execution_id=str(uuid.uuid4()),status="started",accepted=False,checks={},stages=[],
            rows_completed=[],writes=[],inputs={},postflight_failures=[],
            counts=dict(read_attempts=0,reads_completed=0,leaf_attempts=0,leaves_completed=0,
                lift_addition_attempts=0,lift_additions_completed=0,
                candidate_write_attempts=0,candidate_writes_completed=0,
                readback_attempts=0,readbacks_completed=0,
                postflight_attempts=0,postflight_completed=0),
            new_financial_calls=0,new_FIELD_builds=0,new_ODE_solves=0,new_root_calls=0,
            parameter_files_written=0,independent_verification_completed=False,
            qualified_for_science=False)
        self.source=Path(__file__).resolve()
        self.source_sha=hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.result["source_sha256_before"]=self.source_sha
        require(self.source_sha==args.source_sha256,"Frozen extractor source SHA")
        self.save()

    def save(self):
        raw=(json.dumps(self.result,indent=2,allow_nan=False)+"\n").encode()
        require(len(raw)<=256*1024,"Extraction receipt bound")
        pending=self.output/"EXTRACTION_RESULT.pending"
        with pending.open("xb") as f:
            f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(pending,self.output/"EXTRACTION_RESULT.json")

    def gate(self,name,condition):
        self.result["checks"][name]=bool(condition)
        self.save()
        require(condition,name)
        if time.monotonic()-self.started>20:
            raise TimeoutError("Fixed twenty-second extraction gate")

    def read(self,path,label,size,digest):
        self.result["counts"]["read_attempts"]+=1
        self.result["stages"].append(dict(stage="read",label=label,status="started"))
        self.save()
        require(path.is_file() and not path.is_symlink(),"Regular fixed original required")
        with path.open("rb") as f: raw=f.read(size+1)
        require(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,"Original identity: "+label)
        self.sources.append((path,size,digest))
        self.result["inputs"][label]=dict(path=str(path),bytes=size,sha256=digest)
        self.result["counts"]["reads_completed"]+=1
        self.result["stages"][-1]["status"]="completed"
        self.save()
        return raw

    def run(self):
        limits=resource.getrlimit(resource.RLIMIT_AS)
        self.gate("pre_enforced_resources",len(os.sched_getaffinity(0))==1
            and 0<limits[0]<=256*1024**2 and 0<limits[1]<=256*1024**2)
        self.result["resources"]=dict(affinity=sorted(os.sched_getaffinity(0)),
            AS=list(limits),external_wall_required_seconds=25,internal_seconds=20)
        raw=self.read(Path(self.args.field).resolve(),"full_FIELD",FIELD_BYTES,FIELD_SHA)
        proofraw=self.read(Path(self.args.proof).resolve(),"saved_proof",PROOF_BYTES,PROOF_SHA)
        data,proof=parse(raw),parse(proofraw)
        self.gate("original_full_FIELD_and_saved_proof",
            proof["accepted"] is True and proof["leaves"]==157
            and proof["attempts_completed"]==313 and proof["error_term_identities"]==2504
            and proof["subdivided_attempts"]==156
            and proof["twelve_science_checks_retained"] is True
            and proof["FIELD_BUILD_byte_equal"] is True
            and proof["artifact_sha256"]["field"]==FIELD_SHA)
        self.gate("fixed_original_header",
            data["schema"]=="hcsn.ideal_hx_uniform_field.v1" and data["status"]=="accepted"
            and data["admission"]["accepted"] is True and data["degree"]==20
            and rational(data["saturation_location"])==16 and rational(data["tolerance"])==Q(1,10**12)
            and tuple(map(rational,data["base_ratios"]))==tuple(Q.from_float(v) for v in BASE)
            and len(data["patches"])==157 and len(data["attempts"])==313)
        table=dict(schema="hepta.hcsn.fixed-hx-compact-pieces.v1",status="source_complete",
            source_FIELD=dict(bytes=FIELD_BYTES,sha256=FIELD_SHA,schema=data["schema"]),
            saved_proof=dict(bytes=PROOF_BYTES,sha256=PROOF_SHA,commit=PROOF_COMMIT,
                execution_id=proof["execution_id"]),
            extractor_source_sha256=self.source_sha,
            degree=20,domain=["0","16"],patch_count=157,
            base_ratios=[str(rational(v)) for v in data["base_ratios"]],
            admission=data["admission"],tolerance="1/1000000000000",
            delta_g=str(rational(data["maximum_error"])),patches=[])
        previous=Q(0)
        previous_node=None
        for index,original in enumerate(data["patches"]):
            self.result["counts"]["leaf_attempts"]+=1
            self.result["current_leaf"]=dict(index=index,status="started")
            self.save()
            patch=lifted_patch(original,index,self.result["counts"])
            require(rational(patch["left"])==previous,"No gap/overlap in source order")
            if previous_node is not None:
                require(previous_node==patch["left_node"],"Identical shared source node")
            previous=rational(patch["right"]);previous_node=patch["right_node"]
            table["patches"].append(patch)
            self.result["counts"]["leaves_completed"]+=1
            self.result["rows_completed"].append(index)
            self.result["current_leaf"]["status"]="completed"
            self.save()
            if time.monotonic()-self.started>20:
                raise TimeoutError("Fixed extraction budget")
        delta=max(rational(p["error_terms"]["total"]) for p in table["patches"])
        self.gate("full_continuous_cover_and_original_delta",
            previous==16 and delta==rational(table["delta_g"])==rational(proof["maximum_error"])
            and 0<=delta<=Q(1,10**12))
        candidate=encode(table)
        self.result["candidate_bytes"]=len(candidate)
        self.result["candidate_sha256"]=hashlib.sha256(candidate).hexdigest()
        self.gate("ordinary_data_size_gate",len(candidate)<=MAX_TABLE_BYTES)
        path=self.output/"COMPACT_FIELD.json"
        row=dict(name=path.name,status="attempted",bytes=len(candidate),
            sha256=self.result["candidate_sha256"])
        self.result["writes"].append(row)
        self.result["counts"]["candidate_write_attempts"]+=1
        self.save()
        with path.open("xb") as f:
            row["status"]="opened";f.write(candidate);row["status"]="written"
            f.flush();os.fsync(f.fileno());row["status"]="fsynced"
        self.result["counts"]["candidate_writes_completed"]+=1
        self.result["counts"]["readback_attempts"]+=1
        self.save()
        observed=path.read_bytes()
        require(observed==candidate,"Exact candidate write/readback")
        self.result["counts"]["readbacks_completed"]+=1
        row["status"]="readback_verified"
        self.gate("candidate_bytes_read_back",hashlib.sha256(observed).hexdigest()==row["sha256"])
        self.result["status"]="completed"

    def finish(self):
        try:
            for path,size,digest in self.sources:
                self.result["counts"]["postflight_attempts"]+=1
                self.save()
                with path.open("rb") as f: raw=f.read(size+1)
                require(len(raw)==size and hashlib.sha256(raw).hexdigest()==digest,
                        "Original changed after extraction")
                self.result["counts"]["postflight_completed"]+=1
            current=hashlib.sha256(self.source.read_bytes()).hexdigest()
            self.result["source_sha256_after"]=current
            expected=dict(read_attempts=2,reads_completed=2,leaf_attempts=157,leaves_completed=157,
                lift_addition_attempts=5966,lift_additions_completed=5966,
                candidate_write_attempts=1,candidate_writes_completed=1,
                readback_attempts=1,readbacks_completed=1,postflight_attempts=2,postflight_completed=2)
            self.result["checks"]["source_inputs_and_counts"]=(
                current==self.source_sha==self.args.source_sha256 and self.result["counts"]==expected)
        except BaseException as error:
            self.result["checks"]["source_inputs_and_counts"]=False
            self.result["postflight_failures"].append(dict(type=type(error).__name__,message=str(error)))
        elapsed=time.monotonic()-self.started
        self.result["seconds_before_final_write"]=elapsed
        usage=resource.getrusage(resource.RUSAGE_SELF)
        self.result["rusage"]=dict(user_seconds=usage.ru_utime,system_seconds=usage.ru_stime,
            maximum_rss_bytes=usage.ru_maxrss*1024)
        self.result["accepted"]=(self.result["status"]=="completed"
            and not self.result["postflight_failures"] and elapsed<=20
            and len(self.result["checks"])==7 and all(self.result["checks"].values()))
        if not self.result["accepted"]: self.result["status"]="failed"
        self.save()
        return 0 if self.result["accepted"] else 2

def main():
    sys.set_int_max_str_digits(200000)
    parser=argparse.ArgumentParser()
    for key in ("field","proof","output","source-sha256"):
        parser.add_argument("--"+key,required=True)
    args=parser.parse_args()
    operation=Extractor(args)
    try:
        operation.run()
    except BaseException as error:
        operation.result["status"]="failed"
        operation.result["failure"]=dict(type=type(error).__name__,message=str(error),
                                         traceback=traceback.format_exc())
        operation.save()
    return operation.finish()

if __name__=="__main__":
    raise SystemExit(main())
