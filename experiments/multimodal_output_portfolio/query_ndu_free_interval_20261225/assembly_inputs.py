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
from retained_arrays import identity, layout, npz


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


def _normalize(values,work):
    if type(values) is not tuple or not values or any(type(x) is not Q or x<=0 for x in values):
        raise Invalid("Positive finite retained masses")
    total=Q()
    for x in values:total=work.arithmetic("add",total,x)
    result=tuple(work.arithmetic("div",x,total) for x in values)
    return result,total


def _roundtrip(value,word,work):
    work.tick("probability_roundtrip_words")
    if struct.pack("<d",float(value))!=struct.pack("<d",word):
        raise Invalid("Original exact law to binary64 word roundtrip differs")


def load_inputs(head_path,oracle_path,source_root,work,store):
    pins=json.loads((Path(source_root)/"INPUT_PINS.json").read_bytes())
    head=Archive(head_path,pins["head_archive"],1457)
    try:
        oracle=Archive(oracle_path,pins["oracle_archive"],107)
        try:return _load(head,oracle,pins,Path(source_root),work,store)
        finally:oracle.close()
    finally:head.close()


def _load(head,oracle,pins,root,work,store):
    hm=head.document("source/SOURCE_MANIFEST.json")
    if identity(head.read("source/SOURCE_MANIFEST.json"))["sha256"]!=pins["head_source"]:
        raise Invalid("Original head source pin")
    for name,wanted in pins["head_source_files"].items():
        head.read("source/"+name,wanted)
    old_driver=head.read("source/qualified_optional/qualified_observation/upstream/weighted_implicit_feedback.py")
    if old_driver!=(root/"weighted_implicit_feedback.py").read_bytes():
        raise Invalid("Original scalar coefficient source must be byte-identical")
    om=oracle.document("source_snapshot/SOURCE_MANIFEST.json",pins["oracle_files"]["source_snapshot/SOURCE_MANIFEST.json"])
    if len(om["files"])!=18:raise Invalid("Original oracle source closure")
    for name,wanted in om["files"].items():oracle.read("source_snapshot/"+name,wanted)
    if oracle.read("source_snapshot/exact_arithmetic.py")!=(root/"exact_arithmetic.py").read_bytes():
        raise Invalid("Unchanged qualified outward engine")
    for name,wanted in pins["oracle_files"].items():oracle.read(name,wanted)
    process=oracle.document("science/PROCESS.json")
    execution=oracle.document("EXECUTION.json")
    admission=oracle.document("science/ADMISSION.json")
    result=oracle.document("science/data/RESULT.json")
    saved=oracle.document("science/data/SAVED_INPUT_ADMISSION.json")
    if (process.get("status")!="PASSED" or process.get("error","missing") is not None
            or process.get("finalization_errors")!=[] or execution.get("child_returncode")!=0
            or execution.get("science_passed") is not True
            or admission.get("published_commit")!=pins["oracle_commit"]
            or admission.get("source_manifest")!=pins["oracle_source"]
            or result.get("passed") is not True or result.get("new_model_calls")!=0
            or saved.get("original_archive")!=pins["head_archive"]):
        raise Invalid("Root-admitted retained oracle success identity")
    names=pins["head_files"]
    sname="science/data/000073_static_preparation_parent_return.npz"
    qname="science/data/000154_query_preparation_parent_return.npz"
    bname="science/data/000160_query_preparation_bayes.npz"
    sraw=head.read(sname,names[sname]);qraw=head.read(qname,names[qname])
    if sraw!=qraw:raise Invalid("Static and query parent must be identical")
    parent=npz(qraw);bayes=npz(head.read(bname,names[bname]))
    features=layout(parent["features"],(2,8))
    raw_prior=layout(parent["prior"],(2,3))
    normalized_prior=layout(parent["normalized_prior"],(2,3))
    state=layout(parent["state"],(2,400))
    channels=layout(bayes["K_plus"],(2,3))
    events=layout(bayes["event_probability"],(2,2))
    post=tuple(layout(bayes[k],(2,3)) for k in ("posterior_minus","posterior_plus"))
    if any(not -1<=x<=1 for x in features.values):raise Invalid("Original feature range")
    histories={}
    support=None
    for name in pins["history_ids"]:
        inp=oracle.document("science/data/"+name+"_INPUT.json")
        ret=oracle.document("science/data/"+name+"_RESULT.json")
        problem=inp["problem"]
        if problem["identity"]!=name or ret["identity"]!=name or ret not in result["histories"]:
            raise Invalid("One exact retained history")
        if problem["labels"]!=[1,4,7] or ret["candidate_tokens"]!=[1,4,7]:
            raise Invalid("Three declared supported token actions")
        if len(problem["images"])!=3 or any(len(x)!=32 for x in problem["images"]):
            raise Invalid("Missing image dimensions")
        images=tuple(tuple(rational(x,work) for x in row) for row in problem["images"])
        if any(not Q(0)<=x<=Q(1) for row in images for x in row):
            raise Invalid("Target image cube")
        if support is None:support=images
        if images!=support:raise Invalid("Common complete target support")
        if len(problem["visible_errors"])!=3 or any(rational(x,work)!=0 for x in problem["visible_errors"]):
            raise Invalid("Original visible-copy score contract")
        context,event,mode=inp["context"],inp["event"],inp["mode"]
        if type(context) is not int or context not in (0,1) or type(event) is not int or event not in (0,1):
            raise Invalid("Fixed finite context/history")
        if name!=mode+"_context"+str(context)+"_event"+str(event):
            raise Invalid("History path binding")
        raw=tuple(Q.from_float((normalized_prior if mode=="static" else post[event]).at(context,j)) for j in range(3))
        recorded=tuple(rational(x,work) for x in inp["beta_normalization"]["raw_dyadic_words"])
        beta,total=_normalize(raw,work)
        if raw!=recorded or beta!=tuple(rational(x,work) for x in problem["beta"]):
            raise Invalid("Oracle normalized saved beta identity")
        token_results=ret["tokens"]
        if len(token_results)!=3:raise Invalid("Exactly three saved terminal solves")
        bounds=[]
        for token,row in zip((1,4,7),token_results):
            if (row["token"]!=token or row["problem"]!=name or row["iterations"]!=32
                    or row["new_model_calls"]!=0 or len(row["u"])!=32):
                raise Invalid("Retained eighteen-result contract")
            bounds.append(interval(row["optimal_terminal_moment"],work))
        best=interval(ret["free_terminal_optimal_moment"],work)
        if best!=Interval(min(x.lower for x in bounds),min(x.upper for x in bounds)) or best.lower<=0:
            raise Invalid("Saved all-action minimum interval")
        histories[name]={"mode":mode,"context":context,"event":event,"beta":beta,
            "beta_raw_total":total,"moment":best,"tokens":token_results,"source_input":identity(
            oracle.read("science/data/"+name+"_INPUT.json")),"source_result":identity(
            oracle.read("science/data/"+name+"_RESULT.json"))}
    rows=[]
    for context in (0,1):
        raw=tuple(Q.from_float(raw_prior.at(context,j)) for j in range(3))
        beta,total=_normalize(raw,work)
        k=tuple(Q.from_float(channels.at(context,j)) for j in range(3))
        if any(not Q(1,16)<=x<=Q(15,16) for x in k):raise Invalid("Frozen channel floor")
        products=tuple(work.arithmetic("mul",x,y) for x,y in zip(beta,k))
        p=Q()
        for x in products:p=work.arithmetic("add",p,x)
        if not Q(0)<p<Q(1):raise Invalid("Both saved events are possible")
        q=work.arithmetic("sub",Q(1),p)
        _roundtrip(q,events.at(context,0),work);_roundtrip(p,events.at(context,1),work)
        for j in range(3):
            _roundtrip(beta[j],normalized_prior.at(context,j),work)
            minus=work.arithmetic("div",work.arithmetic("mul",beta[j],1-k[j]),q)
            plus=work.arithmetic("div",products[j],p)
            _roundtrip(minus,post[0].at(context,j),work);_roundtrip(plus,post[1].at(context,j),work)
        ewords=tuple(Q.from_float(events.at(context,e)) for e in (0,1))
        enorm,etotal=_normalize(ewords,work)
        defects=tuple(work.arithmetic("sub",work.arithmetic("add",
            work.arithmetic("mul",q,histories["query_context"+str(context)+"_event0"]["beta"][j]),
            work.arithmetic("mul",p,histories["query_context"+str(context)+"_event1"]["beta"][j])),beta[j]) for j in range(3))
        rows.append({"context":context,"original_prior_words":raw,"prior_normalized":beta,
            "prior_word_total":total,"K_plus_words":k,"p_original_fraction":p,
            "saved_event_words":ewords,"saved_event_total":etotal,"p_oracle_normalized_words":enorm[1],
            "p_difference":work.arithmetic("sub",p,enorm[1]),"normalized_leaf_bayes_defect":defects})
    baseline=rational(saved["hard_reference_ce_word"],work)
    if baseline!=Q.from_float(.5069809708285984):raise Invalid("Original B19 unchanged")
    record={"head_archive":pins["head_archive"],"oracle_archive":pins["oracle_archive"],
        "selected_head_reads":head.read_records,"selected_oracle_reads":oracle.read_records,
        "histories":histories,"probability_rows":rows,"fixed_baseline":baseline,
        "parent_features_f64_le":features.raw.hex(),"parent_features_shape":features.shape,
        "parent_state_identity":identity(state.raw),"historical_coefficients_available":False,
        "new_oracle_solves":0,"new_model_calls":0,"new_data":0,
        "declared_law":"original Fraction events plus separately normalized saved F64 leaf beta"}
    store.save("INPUT_ADMISSION.json",record)
    return {"features":features,"histories":histories,"probability_rows":rows,
            "baseline":baseline,"admission":record}
