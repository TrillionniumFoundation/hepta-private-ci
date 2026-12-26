"""Fixed CB85 Belief fork. NumPy is injected only by an admitted future runner."""
import hashlib,json,math,struct,sys

NUISANCE=(1,3,4,5,6,9,10,11,14,15,18,19,22,23,26,27,30,31,34,35)
KEEP=tuple(j for j in range(85) if j not in NUISANCE)
SHAPES={"w1":(48,85),"b1":(48,),"w2":(4,48),"b2":(4,)}
MODES=("FORK_IDENTITY","INPUT_ONLY","WEIGHTS_ONLY","PROJECTED_BELIEF")
PRIMARY="PROJECTED_BELIEF"
PARENT={"bytes":384439,"sha256":"a8ee86a325ff01069177f33b3c7f617d5d2fa7135336779d99a261e43a1a3ea2"}
ZERO=bytes(8)
def need(ok,message):
    if not ok:raise ValueError(message)
def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def fword(x):
    need(type(x) is float and math.isfinite(x),"finite Python binary64")
    return struct.pack("<d",x)
def network_identity(network):
    h=hashlib.sha256();size=0
    for k in SHAPES:
        b=network[k].tobytes(order="C");h.update(k.encode()+b"\0"+b);size+=len(b)
    return {"payload_bytes":size,"tagged_sha256":h.hexdigest()}
def _network_copy(np,network):
    need(type(network) is dict and set(network)==set(SHAPES),"exact head fields")
    out={}
    for k,shape in SHAPES.items():
        a=np.array(network[k],dtype=np.float64,copy=True,order="C")
        need(a.shape==shape and a.dtype==np.dtype("<f8") and a.flags.c_contiguous
             and np.isfinite(a).all(),"original finite binary64 head layout")
        out[k]=a
    return out
def prepare_parent(np,parent):
    """Call after whole original/capture admission. No parent field is mutated."""
    need(sys.byteorder=="little" and np.__version__=="2.3.5","frozen binary64 base")
    before=canonical(parent);need(identity(before)==PARENT,"complete fixed parent identity")
    need(parent["schema"]=="joint-policy-v1" and parent["family"]!="gru"
         and parent["n_grid"]==31 and parent["public_dimensions"]==43
         and parent["head_dimensions"]==[85,48,4],"fixed non-GRU parent schema")
    reference=_network_copy(np,parent["network"])
    projected=_network_copy(np,parent["network"])
    projected["w1"][:,list(NUISANCE)]=0.0
    old=reference["w1"].tobytes(order="C");new=projected["w1"].tobytes(order="C")
    changed_words=changed_values=negative_zero_replaced=0
    for j in range(48*85):
        a,b=old[j*8:(j+1)*8],new[j*8:(j+1)*8]
        if j%85 in NUISANCE:
            need(b==ZERO,"projected W1 nuisance word is canonical +0")
            changed_words+=a!=b
            av,bv=struct.unpack("<d",a)[0],struct.unpack("<d",b)[0]
            changed_values+=av!=bv
            negative_zero_replaced+=a==b"\0\0\0\0\0\0\0\x80"
        else:need(a==b,"off-mask W1 word unchanged")
    for k in ("b1","w2","b2"):
        need(reference[k].tobytes(order="C")==projected[k].tobytes(order="C"),
             "all other head words unchanged")
    for network in (reference,projected):
        for a in network.values():a.flags.writeable=False
    need(canonical(parent)==before,"original full artifact unchanged")
    receipt={"schema":"CB85-fixed-Belief-fork-preparation-v1","parent":PARENT,
      "reference":network_identity(reference),"projected":network_identity(projected),
      "nuisance_columns":list(NUISANCE),"forced_W1_coordinates":960,
      "actually_changed_W1_words":changed_words,"actually_changed_W1_values":changed_values,
      "negative_zero_words_canonicalized":negative_zero_replaced,
      "off_mask_W1_and_other_arrays_word_equal":True,
      "original_shared_network_edits":0,"new_standalone_branch_words":4324,
      "new_standalone_branch_payload_bytes":34592,
      "temporary_control_head_words":4324,"new_free_parameters_fitted":0,
      "training_steps":0,"forward_calls":0,
      "deployed_Q_source":"unchanged original A outputs, never the copied branch outputs"}
    return {"reference":reference,"projected":projected,"receipt":receipt}
def verify_prepared(prepared):
    need(network_identity(prepared["reference"])==prepared["receipt"]["reference"]
         and network_identity(prepared["projected"])==prepared["receipt"]["projected"],
         "both fixed branch network images unchanged")
def project_words(raw):
    """Canonical projection on captured bytes, without a neural evaluation."""
    need(type(raw) is bytes and len(raw)==85*8,"one retained x85 row")
    need(all(math.isfinite(x) for x in struct.unpack("<85d",raw)),"finite captured x85")
    out=bytearray(raw)
    for j in NUISANCE:out[j*8:(j+1)*8]=ZERO
    return bytes(out)
def evaluate_head(np,prepared,raw,mode):
    """Exactly one 85->48->4 head; no represent, Actor, target, law or graph input."""
    need(mode in MODES,"fixed unselected head mode")
    projected=mode in ("INPUT_ONLY","PROJECTED_BELIEF")
    used=project_words(raw) if projected else raw
    need(type(used) is bytes and len(used)==680,"exact captured row extent")
    x=np.frombuffer(used,dtype="<f8").copy(order="C")
    need(x.shape==(85,) and np.isfinite(x).all(),"finite captured input words")
    n=prepared["projected"] if mode in ("WEIGHTS_ONLY","PROJECTED_BELIEF") else prepared["reference"]
    # Keep both original MatMult shapes and the original bias/sigmoid order.
    hidden=np.tanh(n["w1"] @ x+n["b1"])
    out=n["w2"] @ hidden+n["b2"]
    need(hidden.shape==(48,) and out.shape==(4,) and np.isfinite(hidden).all()
         and np.isfinite(out).all(),"finite branch execution")
    p=float(1/(1+np.exp(-np.clip(out[3],-700,700))))
    need(math.isfinite(p) and 0<=p<=1,"branch probability domain")
    return {"mode":mode,"belief":p,"logit":float(out[3]),
       "out4":out.tolist(),"hidden48_words":hidden.astype("<f8",copy=False).tobytes(order="C"),
       "used_x85_words":used,"head_forward_calls":1,"head_MatMult_calls":2,
       "copied_Q_outputs_discarded":mode!="FORK_IDENTITY"}
def identity_control_gate(result,old_q,old_belief,old_logit,old_h49):
    """No candidate evaluation may begin before this gate passes on all15066 rows."""
    need(result["mode"]=="FORK_IDENTITY" and len(old_q)==6,"identity-only complete A")
    need(type(old_h49) is bytes and len(old_h49)==49*8
         and old_h49[-8:]==struct.pack("<d",1.0),"original H49 with bias one")
    need(result["hidden48_words"]==old_h49[:-8],"captured original hidden48 words")
    out=result["out4"];p=result["belief"]
    q=[0.0,*out[:3],1-2*p,2*p-1]
    need(all(fword(a)==fword(b) for a,b in zip(q,old_q,strict=True))
         and fword(p)==fword(old_belief)
         and fword(result["logit"])==fword(old_logit),"complete old A output words")
    return {"output_words":8,"H49_words":49,"total_words":57,"passed":True}
