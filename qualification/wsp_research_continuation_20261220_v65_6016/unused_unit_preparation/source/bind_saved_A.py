"""Bind the exact FAILED three-arm source and A's saved bytes; no forward at import."""
import hashlib,io,json,zipfile
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def need(ok,why):
    if not ok:raise ValueError(why)
def bind(np,author,raw,protocol,count):
    previous=json.loads(raw["original_failed_result"])
    entry=json.loads(raw["original_entry"]);process=json.loads(raw["original_process"])
    retained=json.loads(raw["original_retained_manifest"]);review=json.loads(raw["after_only_review"])
    need(previous["status"]=="REPLAY_FAILED_OR_INCOMPLETE" and previous["error"]=="audit_denials",
         "original failed provenance retained")
    need(entry["ending_input_guard"] is True and entry["error"]["message"]=="unindexed_output",
         "original output qualification failed")
    need(process["child_launch_attempts"]==1 and process["child_returncode"]==2 and
         process["overall_passed"] is False and process["unknown_launch_outcome"] is False and
         process["timed_out"] is False,"single known failed original process")
    need(review["after_only_passed"] is True and review["original_qualification_passed"] is False,
         "posthoc bytes are not retroactive acceptance")
    need(review["archive"]==protocol["original_archive"],"same original archive")
    need(retained["complete_scientific_run"] is False,"original retained status unchanged")
    for role,item in protocol["inputs"].items():
        need(pin(raw[role])=={k:item[k] for k in ("bytes","sha256")},"input full bytes "+role)
        rel=item.get("original_relative","")
        if rel.startswith("original/") and rel!="original/RETAINED_OUTPUTS.json":
            need(retained["files"].get(rel[9:])==pin(raw[role]),"original member "+role)
    ids=json.loads(raw["row_ids"]);tr=ids["train_row_ids"];te=ids["test_row_ids"]
    need(len(tr)==len(set(tr))==32 and len(te)==len(set(te))==2172 and
         set(tr).isdisjoint(te) and sorted(tr+te)==list(range(2204)),"original full split axis")
    with np.load(io.BytesIO(raw["baseline_npz"]),allow_pickle=False) as data:
        need(set(data.files)=={"W0","b0","W1","b1","W2","b2","meta"},"complete original NPZ members")
        arrays={k:data[k] for k in data.files}
    model=author.MLP.from_npz(arrays);model.validate(10,2,max_hidden=18,max_layers=2)
    need(model.sizes==[10,18,8,2] and model.n_params==368 and model.act=="relu","same architecture")
    words=b"".join(x.astype("<f8",copy=False).tobytes() for pair in zip(model.W,model.b) for x in pair)
    need(words==raw["baseline_parameters"] and len(words)==2944,"A complete368 exact words")
    dormant=np.concatenate([model.W[1][7,:],model.b[1][7:8],model.W[2][:,7]])
    need(dormant.shape==(21,) and bool((dormant.view(np.uint64)==0).all()),"preregistered positive-zero unit")
    count["baseline_parameter_words_checked"]=368;count["dormant_words_checked"]=21
    need(len(raw["train_X"])==2560 and len(raw["train_y"])==256,"train raw dimensions")
    X=np.frombuffer(raw["train_X"],dtype="<f8").reshape(32,10)
    y=np.frombuffer(raw["train_y"],dtype="<i8")
    need(np.isfinite(X).all() and np.isin(y,[0,1]).all(),"finite original train arrays")
    for role,n in (("test_X",173760),("test_y",17376),("baseline_test_logits",34752),
                   ("baseline_test_predictions",17376)):
        need(len(raw[role])==n,"test byte shape without numeric use "+role)
    count["train_input_F64_words_decoded"]=320;count["train_labels_decoded"]=32
    return model,X,y,ids

def model_words(model):
    return b"".join(x.astype("<f8",copy=False).tobytes(order="C") for pair in zip(model.W,model.b) for x in pair)

def support_unchanged(np,original,candidate,count):
    masks=[np.zeros_like(x,dtype=bool) for pair in zip(original.W,original.b) for x in pair]
    masks[2][7,:]=True;masks[3][7]=True;masks[4][:,7]=True
    old=[x for pair in zip(original.W,original.b) for x in pair]
    new=[x for pair in zip(candidate.W,candidate.b) for x in pair]
    need(len(old)==len(new)==6,"all six arrays")
    unchanged=0;outside_bad=0;changed=0
    for a,b,m in zip(old,new,masks):
        need(a.shape==b.shape and a.dtype==b.dtype==np.dtype("float64"),"all six shapes/dtypes")
        diff=a.view(np.uint64)!=b.view(np.uint64)
        unchanged+=int((~m).sum());outside_bad+=int((diff&~m).sum());changed+=int(diff.sum())
    need(unchanged==347,"complete non-edit support count")
    count["noneditable_words_compared"]=unchanged
    return {"noneditable_words":unchanged,"noneditable_mismatches":outside_bad,
            "changed_words":changed,"passed":outside_bad==0 and changed<=21}

