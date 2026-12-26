"""Pinned archives and saved leaf intervals only; no model or oracle imports."""
from fractions import Fraction as Q
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import struct
import zipfile
from exact_arithmetic import Interval, Invalid
from retained_arrays import identity, layout, npz, typed
from geometry_store import encoded


def rational(value,work):
    if type(value) is not dict or set(value)!={"numerator","denominator"}:
        raise Invalid("Explicit exact rational record")
    a,b=value["numerator"],value["denominator"]
    if (type(a) is not str or type(b) is not str or len(a)>4096 or len(b)>4096
            or not a.lstrip("-").isdigit() or not b.isdigit()):
        raise Invalid("Bounded decimal integer record")
    if int(b)<=0:raise Invalid("Positive denominator")
    result=Q(int(a),int(b));work.checked(result)
    return result


def interval(value,work):
    if type(value) is not dict or set(value)!={"type","lower","upper"} or value["type"]!="Interval":
        raise Invalid("Saved outward interval")
    return Interval(rational(value["lower"],work),rational(value["upper"],work))


class Archive:
    def __init__(self,path,wanted,max_members):
        path=Path(path)
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=wanted["bytes"]:
            raise Invalid("Pinned ordinary archive")
        raw=path.read_bytes()
        if identity(raw)!=wanted:raise Invalid("Pinned complete archive SHA/length")
        self.z=zipfile.ZipFile(io.BytesIO(raw))
        infos=self.z.infolist();names=[x.filename for x in infos]
        if len(names)!=len(set(names)) or not 1<=len(names)<=max_members:
            raise Invalid("Bounded unique archive members")
        for item in infos:
            name=PurePosixPath(item.filename);mode=(item.external_attr>>16)&0o170000
            if (name.is_absolute() or ".." in name.parts or str(name)!=item.filename
                    or item.is_dir() or mode not in (0,stat.S_IFREG) or item.file_size>16<<20):
                raise Invalid("Archive path/type/member cap")
        if sum(x.file_size for x in infos)>128<<20:raise Invalid("Archive total expansion cap")
        self.manifest=json.loads(self.z.read("FILE_MANIFEST.json"))["files"]
        if set(names)!=set(self.manifest)|{"FILE_MANIFEST.json"}:
            raise Invalid("Complete archive manifest membership")
        self.read_records={}

    def read(self,name,expected=None):
        if name not in self.manifest:raise Invalid("Requested original member missing")
        info=self.z.getinfo(name)
        if info.file_size>1<<20:raise Invalid("Selected JSON/source/NPZ member cap")
        raw=self.z.read(name);actual=identity(raw)
        if actual!=self.manifest[name] or (expected is not None and actual!=expected):
            raise Invalid("Selected original CRC/SHA/length")
        self.read_records[name]=actual
        return raw

    def document(self,name,expected=None):
        return json.loads(self.read(name,expected))

    def close(self):self.z.close()



def word(value,work):
    if type(value) is not str or len(value)>32:
        raise Invalid("Canonical finite binary64 word")
    try:f=float.fromhex(value)
    except (OverflowError,ValueError):raise Invalid("Binary64 word")
    if f.hex()!=value:raise Invalid("Canonical finite binary64 spelling")
    try:return work.checked(Q.from_float(f))
    except (OverflowError,ValueError):raise Invalid("Finite binary64 word")


def matrix_words(value,rows,cols,work):
    if type(value) is not list or len(value)!=rows or any(type(r) is not list or len(r)!=cols for r in value):
        raise Invalid("Complete recorded matrix words")
    return tuple(tuple(word(x,work) for x in row) for row in value)


def _request(raw,mode,pins,work):
    data=json.loads(raw);req=data["request"];bind=data["bindings"]
    rows=2 if mode=="static" else 4
    mapping=[[event,context] for event in range(rows//2) for context in (0,1)]
    stripped={k:v for k,v in bind.items() if k!="request_identity"}
    digest=hashlib.sha256(encoded(stripped)).hexdigest()
    expected="assembly_"+mode+"/"+digest
    if (req.get("type")!="HeadRequest" or bind.get("label")!="assembly_"+mode
            or req.get("identity")!=expected or bind.get("request_identity")!=expected
            or bind.get("mode")!=mode or bind.get("anchor")!=pins["anchor_seal"]
            or bind.get("cache")!=pins["cache_seals"][mode]
            or bind.get("row_map_event_then_context")!=mapping
            or bind.get("targets_enter_only_offline_objective_gradient") is not True):
        raise Invalid("Actual retained request identity")
    for a,b in (("x_words","x_words"),("theta_words","theta_words"),
                ("gradient_words","gradient_words"),("weights","metric_weights")):
        if req[a]!=bind[b]:raise Invalid("Request and binding fields differ")
    x=matrix_words(req["x_words"],rows,9,work)
    theta=matrix_words(req["theta_words"],9,42,work)
    if (any(abs(v)>1 for row in x for v in row[:8]) or any(row[8]!=1 for row in x)
            or any(abs(v)>(1 if i<8 else 2) for i,row in enumerate(theta) for v in row)):
        raise Invalid("Original feature/bias/parameter box")
    return {"x":x,"theta":theta,"row_map":mapping,"bindings":bind}


def _leaf(raw):
    value=typed(npz(raw))
    if (type(value) is not dict or value.get("__type__")!="observation_terminal.TerminalTape"
            or value.get("labels")!=(1,4,7)):
        raise Invalid("Original typed TerminalTape and supported labels")
    beta=layout(value["prior"],(2,3))
    difference=layout(value["difference"],(2,3,64))
    support=value["support"]
    if (type(support) is not dict or support.get("__type__")!="observation_contracts.ScoreSupport"
            or support.get("labels")!=(1,4,7)):
        raise Invalid("Original complete score support")
    images=layout(support["missing_images"],(3,32))
    visible=tuple(i for i in range(64) if (i//8+i%8)%2==0)
    if any(difference.at(n,k,i)!=0 for n in (0,1) for k in range(3) for i in visible):
        raise Invalid("Visible target-dependent constants must be exact zero")
    return beta,images


def load_inputs(assembly_root,oracle_path,source_root,work,store):
    root=Path(source_root);pins=json.loads((root/"INPUT_PINS.json").read_bytes())
    original=Path(assembly_root)
    actual={}
    for name,wanted in pins["assembly_members"].items():
        path=original/name
        if path.is_symlink() or not path.is_file() or path.stat().st_size!=wanted["bytes"]:
            raise Invalid("Pinned selected assembly regular member")
        raw=path.read_bytes()
        if identity(raw)!=wanted:raise Invalid("Selected assembly byte identity")
        actual[name]=raw
        store.raw("inputs/assembly/"+name,raw)
    sm=json.loads(actual["science/FILE_MANIFEST.json"])
    for name,wanted in pins["assembly_members"].items():
        if name.startswith("science/") and name!="science/FILE_MANIFEST.json":
            if sm["files"].get(name[len("science/"):])!=wanted:
                raise Invalid("Selected assembly members not in original science manifest")
    execution=json.loads(actual["EXECUTION.json"])
    admission=json.loads(actual["science/ADMISSION.json"])
    process=json.loads(actual["science/PROCESS.json"])
    if (execution.get("child_returncode")!=0 or execution.get("science_passed") is not True
            or execution.get("child_terminal") is not True or execution.get("timed_out") is not False
            or execution.get("error") is not None or execution.get("role")!="assembly"
            or execution.get("science_manifest")!=pins["assembly_members"]["science/FILE_MANIFEST.json"]
            or process.get("status")!="PASSED" or process.get("failure_type","missing") is not None
            or process.get("finalization_errors")!=[] or sm.get("finalization_errors")!=[]
            or admission.get("role")!="assembly" or admission.get("source_commit")!=pins["assembly_commit"]
            or admission.get("source_manifest")!=pins["assembly_source"]):
        raise Invalid("Pinned successful assembly controls")
    requests={mode:_request(actual["science/qp/assembly_"+mode+"/ACTUAL_REQUEST.json"],mode,pins,work)
              for mode in ("static","query")}
    if requests["static"]["theta"]!=requests["query"]["theta"]:
        raise Invalid("Both original independent heads must use the same retained anchor words")
    leaves={
        ("static",0):_leaf(actual["science/data/000078_assembly_static_terminal_complete_return.npz"]),
        ("query",0):_leaf(actual["science/data/000306_assembly_query_terminal_complete_return.npz"]),
        ("query",1):_leaf(actual["science/data/000308_assembly_query_terminal_complete_return.npz"])}
    oracle=Archive(oracle_path,pins["oracle_archive"],107)
    try:
        for name,wanted in pins["oracle_files"].items():
            store.raw("inputs/oracle/"+name,oracle.read(name,wanted))
        om=oracle.document("source_snapshot/SOURCE_MANIFEST.json")
        if len(om["files"])!=18:raise Invalid("Fixed original eighteen-source oracle closure")
        for name,wanted in om["files"].items():
            raw=oracle.read("source_snapshot/"+name,wanted)
            store.raw("inputs/oracle/source_snapshot/"+name,raw)
        if oracle.read("source_snapshot/exact_arithmetic.py")!=(root/"exact_arithmetic.py").read_bytes():
            raise Invalid("Pinned unchanged outward logarithm implementation")
        op=oracle.document("science/PROCESS.json");oe=oracle.document("EXECUTION.json")
        oa=oracle.document("science/ADMISSION.json");result=oracle.document("science/data/RESULT.json")
        saved=oracle.document("science/data/SAVED_INPUT_ADMISSION.json")
        if (op.get("status")!="PASSED" or op.get("error","missing") is not None
                or op.get("finalization_errors")!=[] or oe.get("child_returncode")!=0
                or oe.get("science_passed") is not True or result.get("passed") is not True
                or result.get("new_model_calls")!=0 or oa.get("published_commit")!=pins["oracle_commit"]
                or oa.get("source_manifest")!=pins["oracle_source"]
                or saved.get("original_archive")!=pins["head_archive"]):
            raise Invalid("Pinned complete retained oracle outcome")
        histories={}
        for name in pins["history_ids"]:
            inp=oracle.document("science/data/"+name+"_INPUT.json")
            ret=oracle.document("science/data/"+name+"_RESULT.json")
            problem=inp["problem"];mode=inp["mode"];context=inp["context"];event=inp["event"]
            if (mode not in ("static","query") or type(context) is not int or context not in (0,1)
                    or type(event) is not int or event not in range(1 if mode=="static" else 2)
                    or name!=mode+"_context"+str(context)+"_event"+str(event)
                    or problem["identity"]!=name or ret["identity"]!=name
                    or ret not in result["histories"] or problem["labels"]!=[1,4,7]
                    or ret["candidate_tokens"]!=[1,4,7]):
                raise Invalid("One of the six complete retained histories")
            beta_array,image_array=leaves[(mode,event)]
            raw=tuple(work.checked(Q.from_float(beta_array.at(context,k))) for k in range(3))
            if any(x<=0 for x in raw):raise Invalid("Strictly positive retained target masses")
            mass=work.total(raw);beta=tuple(work.div(x,mass) for x in raw)
            recorded=tuple(rational(x,work) for x in inp["beta_normalization"]["raw_dyadic_words"])
            if (raw!=recorded or mass!=rational(inp["beta_normalization"]["raw_total_mass"],work)
                    or beta!=tuple(rational(x,work) for x in problem["beta"])):
                raise Invalid("Assembly and oracle normalized real target law differ")
            images=tuple(tuple(rational(x,work) for x in row) for row in problem["images"])
            if (len(images)!=3 or any(len(row)!=32 for row in images)
                    or any(not 0<=x<=1 for row in images for x in row)
                    or images!=tuple(tuple(Q.from_float(image_array.at(k,j)) for j in range(32)) for k in range(3))
                    or len(problem["visible_errors"])!=3
                    or any(rational(x,work)!=0 for x in problem["visible_errors"])):
                raise Invalid("Exact missing support/visible-copy compatibility")
            tokens=ret["tokens"];parsed=[]
            if len(tokens)!=3:raise Invalid("All three retained terminal returns required")
            for expected,row in zip((1,4,7),tokens):
                if (row["token"]!=expected or row["problem"]!=name or row["iterations"]!=32
                        or row["new_model_calls"]!=0 or len(row["u"])!=32):
                    raise Invalid("Eighteen original completed finite terminal solutions")
                center=tuple(rational(x,work) for x in row["u"])
                if any(not 0<=x<=1 for x in center):raise Invalid("Original center cube")
                moment=interval(row["moment_at_u"],work)
                if moment.lower<=0:raise Invalid("Positive retained center moment")
                parsed.append({"token":expected,"center":center,"attained_center_moment":moment,
                    "optimal_terminal_moment":interval(row["optimal_terminal_moment"],work),
                    "saved_utility_gap_upper":rational(row["utility_gap_upper"],work)})
            # This predeclared choice uses the saved attained-center upper bound, not an unattained optimum.
            chosen=min(parsed,key=lambda row:(row["attained_center_moment"].upper,row["token"]))
            histories[name]={"mode":mode,"event":event,"context":context,"beta":beta,
                "raw_beta_mass":mass,"raw_beta_words":raw,"images":images,"all_tokens":parsed,
                "chosen":chosen,"historical_saved_token":ret["best_saved_upper_bound_witness_token"],
                "normalized_real_minus_saved_scorer":ret["normalized_real_minus_saved_scorer"],
                "source_input":pins["oracle_files"]["science/data/"+name+"_INPUT.json"],
                "source_result":pins["oracle_files"]["science/data/"+name+"_RESULT.json"]}
        baseline=rational(saved["hard_reference_ce_word"],work)
        if baseline!=Q.from_float(.5069809708285984):raise Invalid("Original hard B19 changed")
        value={"requests":requests,"histories":histories,"baseline":baseline,
            "assembly_members":pins["assembly_members"],"oracle_reads":oracle.read_records,
            "oracle_archive":pins["oracle_archive"],"eighteen_results_reused":18,
            "law_semantics":"Normalized real law of retained binary64 masses; not original whole-graph IEEE.",
            "new_model_calls":0,"new_oracle_solves":0,"new_data":0}
        store.save("INPUT_ADMISSION.json",value)
        return value
    finally:oracle.close()
