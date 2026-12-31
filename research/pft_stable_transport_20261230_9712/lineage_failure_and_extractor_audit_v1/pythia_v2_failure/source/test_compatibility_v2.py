"""New schema/head-role/error mocks only; no real ML imports."""
import contextlib
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace
class Tensor:
    def __init__(self,shape,dtype="torch.float32",value=None):
        self.shape=tuple(shape);self.dtype=dtype
        self.device=SimpleNamespace(type="cpu");self.layout="torch.strided"
        self.value=value if value is not None else ("unchanged",id(self))
class Model:
    def __init__(self,failure=None,returned_missing=False):
        self.head=SimpleNamespace(weight=Tensor((50304,128)),bias=None)
        self.lm_head=self.head
        self.state={"gpt_neox.embed_in.weight":Tensor((3,2)),
                    "gpt_neox.final_layer_norm.weight":Tensor((2,)),
                    "lm_head.weight":self.head.weight}
        self.extra_alias=False;self.failure=failure;self.returned_missing=returned_missing
        self.calls=[];self.last_mapping=None
    def get_output_embeddings(self):return self.head
    def named_parameters(self,remove_duplicate=True):
        rows=list(self.state.items())
        return rows+[("unexpected_alias.weight",self.head.weight)] if self.extra_alias else rows
    def state_dict(self):return dict(self.state)
    def load_state_dict(self,state,strict=False):
        self.calls.append({"strict":strict});self.last_mapping=state
        if self.failure:raise RuntimeError(self.failure)
        return SimpleNamespace(missing_keys=["synthetic"] if self.returned_missing else [],unexpected_keys=[])
def fixture(legacy=False,dtype="torch.float32"):
    m=Model()
    s={("embed_out.weight" if legacy and k=="lm_head.weight" else k):
       Tensor(v.shape,dtype,("original",k)) for k,v in m.state.items()}
    return m,s
def check(ctx,value,name):
    ctx["assertions_attempted"]+=1
    if not value:raise AssertionError(name)
    ctx["assertions_completed"]+=1
def call(ctx,L,m,s,path,policy=None):
    path.mkdir();result={"phase":"synthetic_load"}
    counts={"strict_state_load_attempted":0,"strict_state_load_completed":0}
    ctx["fixture_counts"]["loader_admission_attempts"]+=1
    try:
        value=L.load_checkpoint_strict(m,s,Tensor,L.POLICY if policy is None else policy,path,result,counts)
        return value,result,counts
    finally:
        ctx["fixture_counts"]["strict_mock_calls"]+=len(m.calls)
        ctx["fixture_counts"]["strict_mock_completed"]+=counts["strict_state_load_completed"]
        ctx["partial_cases"].append({"case":path.name,"load_counts":counts,"schema_status":result.get("loader_schema",{}).get("status"),"strict_mock_calls":len(m.calls)})
def identity_mapping(ctx,L,root,runner):
    m,s=fixture();before={k:(id(v),v.value) for k,v in s.items()}
    (key,head),r,c=call(ctx,L,m,s,root/"identity")
    check(ctx,key=="lm_head.weight" and head is m.head,"getter key")
    check(ctx,r["loader_schema"]["mode"]=="identity","identity mode")
    check(ctx,m.calls==[{"strict":True}] and c=={"strict_state_load_attempted":1,"strict_state_load_completed":1},"strict once")
    check(ctx,{k:(id(v),v.value) for k,v in s.items()}==before,"original values")
    check(ctx,all(m.last_mapping[k] is s[k] for k in s),"same objects")
    check(ctx,json.loads((root/"identity/LOAD_SCHEMA.private.json").read_text())==r["loader_schema"],"schema persisted")
def legacy_mapping(ctx,L,root,runner):
    m,s=fixture(True,"torch.float16");before={k:(id(v),v.value) for k,v in s.items()}
    (key,head),r,c=call(ctx,L,m,s,root/"legacy")
    check(ctx,r["loader_schema"]["mode"]=="unique_legacy_head_rename","legacy mode")
    check(ctx,m.last_mapping[key] is s["embed_out.weight"] and "embed_out.weight" not in m.last_mapping,"one rename")
    check(ctx,set(m.last_mapping)==set(m.state),"full coverage")
    check(ctx,{k:(id(v),v.value) for k,v in s.items()}==before,"no transformation")
    check(ctx,all(v=="torch.float16 -> torch.float32" for v in r["loader_schema"]["dtype_copy_semantics"].values()),"copy semantics")
    check(ctx,c["strict_state_load_attempted"]==c["strict_state_load_completed"]==1,"single strict")
def reject(ctx,L,root,name,m,s,reason,policy=None):
    try:call(ctx,L,m,s,root/name,policy)
    except ValueError as e:check(ctx,reason in str(e),name+" reason")
    else:raise AssertionError(name+" accepted")
    check(ctx,m.calls==[],name+" before strict")
    report=json.loads((root/name/"LOAD_SCHEMA.private.json").read_text())
    check(ctx,report["status"]=="rejected_before_strict_copy",name+" persisted")
def keys_collision_coverage(ctx,L,root,runner):
    m,s=fixture(True);s["lm_head.weight"]=Tensor((50304,128))
    reject(ctx,L,root,"both_heads",m,s,"unique_approved")
    m,s=fixture(True);s["other.weight"]=Tensor((2,))
    reject(ctx,L,root,"extra_key",m,s,"unique_approved")
    m,s=fixture(True);del s["gpt_neox.final_layer_norm.weight"]
    reject(ctx,L,root,"missing_body",m,s,"unique_approved")
    m,s=fixture();policy=copy.deepcopy(L.POLICY);policy["strict_state_load"]=False
    reject(ctx,L,root,"changed_policy",m,s,"frozen_rule",policy)
def shape_dtype(ctx,L,root,runner):
    m,s=fixture(True);s["gpt_neox.embed_in.weight"]=Tensor((2,3))
    reject(ctx,L,root,"wrong_shape",m,s,"shape_mismatch")
    for i,dtype in enumerate(("torch.float64","torch.bfloat16","torch.int64")):
        m,s=fixture(True,dtype)
        reject(ctx,L,root,"wrong_dtype_"+str(i),m,s,"dtype_not_lossless")
    m,s=fixture();m.state["gpt_neox.embed_in.weight"].dtype="torch.float16"
    reject(ctx,L,root,"expected_half",m,s,"expected_state_not_f32")
    m,s=fixture()
    for i in range(257):s["extra."+str(i)]=Tensor((1,))
    reject(ctx,L,root,"roster_cap",m,s,"tensor_count")
def registered_head_role(ctx,L,root,runner):
    m,s=fixture();m.extra_alias=True
    reject(ctx,L,root,"alias",m,s,"identity_or_alias")
    m,s=fixture();m.head=SimpleNamespace(weight=m.lm_head.weight,bias=None)
    reject(ctx,L,root,"proxy",m,s,"registered_module_identity")
    m,s=fixture();m.head.bias=Tensor((50304,))
    reject(ctx,L,root,"biased_head",m,s,"output_head_module")
    m,s=fixture();m.state["other_head.weight"]=m.state.pop("lm_head.weight")
    reject(ctx,L,root,"wrong_registered_key",m,s,"identity_or_alias")
def strict_return_contract(ctx,L,root,runner):
    m,s=fixture();m.returned_missing=True
    try:call(ctx,L,m,s,root/"bad_strict_return")
    except ValueError as e:check(ctx,"returned_unmatched" in str(e),"strict malformed return")
    else:raise AssertionError("malformed strict return accepted")
    check(ctx,m.calls==[{"strict":True}],"strict true retained")
    check(ctx,ctx["partial_cases"][-1]["load_counts"]=={"strict_state_load_attempted":1,"strict_state_load_completed":1},"returned before validation")
    check(ctx,json.loads((root/"bad_strict_return/LOAD_SCHEMA.private.json").read_text())["status"]=="admitted_before_strict_copy","pre-copy schema scope")
def exception_budget_and_io(ctx,L,root,runner):
    p=root/"large_exception";p.mkdir();result={"phase":"synthetic"}
    message="synthetic-boundary-"*40000
    ctx["fixture_counts"]["exception_capture_calls"]+=1
    L.record_exception(RuntimeError(message),p,result)
    raw=(p/"EXCEPTION.private.json").read_bytes();d=json.loads(raw)
    check(ctx,len(raw)<=L.DETAIL_CAP and d["truncated"],"bounded oversized error")
    check(ctx,d["original_message_bytes"]==len(message.encode()) and d["original_message_sha256"]==hashlib.sha256(message.encode()).hexdigest(),"untruncated message identity")
    p=root/"exception_io";p.mkdir();(p/"EXCEPTION.private.json").write_bytes(b"existing")
    result={"phase":"synthetic"};stderr=io.StringIO()
    ctx["fixture_counts"]["exception_capture_calls"]+=1
    with contextlib.redirect_stderr(stderr):L.record_exception(RuntimeError("exact preserved failure"),p,result)
    check(ctx,(p/"EXCEPTION.private.json").read_bytes()==b"existing","no overwrite")
    check(ctx,result["failure_detail"]["persisted"] is False and result["failure_detail"]["stderr_fallback_completed"],"failed file recorded")
    check(ctx,json.loads(stderr.getvalue())["message"]=="exact preserved failure","stderr complete fallback")
def actual_runner_main_integration(ctx,L,root,runner):
    target=root/"main_stub";message="synthetic strict RuntimeError\nmissing or incompatible checkpoint tensor"
    model,state=fixture(True,"torch.float16");model.failure=message
    old_perform,old_argv=runner.perform,sys.argv
    def fake_perform(args,result):
        result["phase"]="synthetic_strict_load"
        loads={"strict_state_load_attempted":0,"strict_state_load_completed":0}
        result["load_counts"]=loads
        ctx["fixture_counts"]["loader_admission_attempts"]+=1
        try:L.load_checkpoint_strict(model,state,Tensor,L.POLICY,args.out,result,loads)
        finally:
            ctx["fixture_counts"]["strict_mock_calls"]+=len(model.calls)
            ctx["fixture_counts"]["strict_mock_completed"]+=loads["strict_state_load_completed"]
            ctx["partial_cases"].append({"case":"main_stub","load_counts":loads,
                "schema_status":result["loader_schema"]["status"],"strict_mock_calls":len(model.calls)})
    arguments=["mock-runner"]
    for k in ("cache","prepared","assets-manifest","model-assets-manifest","source-manifest","protocol"):
        arguments.extend(["--"+k,str(root/"unused")])
    arguments.extend(["--out",str(target),"--protocol-sha256","0"*64,"--source-sha256","0"*64])
    ctx["fixture_counts"]["actual_runner_main_mock_calls"]+=1
    ctx["fixture_counts"]["exception_capture_calls"]+=1
    stdout=io.StringIO()
    try:
        runner.perform=fake_perform;sys.argv=arguments
        with contextlib.redirect_stdout(stdout):code=runner.main()
    finally:runner.perform=old_perform;sys.argv=old_argv
    result=json.loads((target/"RESULTS.json").read_text())
    detail=json.loads((target/"EXCEPTION.private.json").read_text())
    check(ctx,code==1 and result["status"]=="execution_failed","actual main failure")
    check(ctx,result["load_counts"]=={"strict_state_load_attempted":1,"strict_state_load_completed":0},"partial strict counts")
    check(ctx,result["forward_counts"]["attempted"]==0 and result["construction_attempts"]==0,"no science")
    check(ctx,detail["message"]==message and not detail["truncated"],"full real-entry error")
    check(ctx,"load_state_dict" in detail["traceback"] and "RuntimeError" in detail["traceback"],"complete traceback")
    check(ctx,result["failure_detail"]["persisted"] and result["failure_detail"]["sha256"]==hashlib.sha256((target/"EXCEPTION.private.json").read_bytes()).hexdigest(),"bound failure detail")
    output=json.loads((target/"OUTPUT_MANIFEST.json").read_text())
    names={r["path"] for r in output["files"]}
    check(ctx,{"LOAD_SCHEMA.private.json","EXCEPTION.private.json","RESULTS.json"}<=names,"original collector-visible files")
    check(ctx,json.loads(stdout.getvalue())["status"]=="execution_failed","main return receipt")
GROUPS=[identity_mapping,legacy_mapping,keys_collision_coverage,shape_dtype,
        registered_head_role,strict_return_contract,exception_budget_and_io,
        actual_runner_main_integration]



