"""Verify one real committed Skill call through normal and cold native Verifier entry points."""
from pathlib import Path
import copy, hashlib, json, os, resource, sys, time, traceback
ROOT=Path("/data/hepta-verify-skill-bb062-cross-owner-20261209-v1")
OWNER=Path("/data/hepta-sql-skill-bb062-one-read-qualification-20261209-v1/next-owner")
PRODUCT={"binary_bytes":30350760,"binary_path":"/data/hepta-typed-sql-verification-skill-6f88-20261209-v2/verification_sql","binary_sha256":"5fd1c83f9827a792ec88474df5f8aa84b0116c8485f3ca22ab702af10b8fb126","bridge_path":"/data/hepta-typed-sql-verification-skill-6f88-20261209-v2/work/codex-rs/hepta-neuron/examples/verification_sql/bridge.py","bridge_sha256":"fea42516243135b6609c3128c4dd850a45adb1850553b528a8872ca481d1079e","helper_path":"/data/hepta-typed-sql-verification-skill-6f88-20261209-v2/work/codex-rs/hepta-neuron/examples/verification_sql/sql_observe.py","helper_sha256":"241d36c29a259b6ecd0905c8eacb5bb86b68097a65b52bda8ddef92d09862770"}
SKILL={"root":"/data/hepta-sql-skill-bb062-one-read-qualification-20261209-v1/skill-cell","binary_path":"/data/hepta-sql-skill-cell-6f88-20261209-v1/sql_skill_execution-v3","binary_sha256":"eb9786e423e74c044ee7c1de66f70d3a398bca072dd8f79bc0370d43b0e3136a","enrollment_sha256":"aa1a36a0b43be248c607f804728938fa82e54715788d54617eb88133782c7748"}
sys.path.insert(0,str(Path(PRODUCT["bridge_path"]).parent))
from bridge import VerificationCell, save

def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(path): return json.loads(path.read_bytes())
def source_snapshot():
    paths=[OWNER/"world.sqlite",OWNER/"PLAN.json",OWNER/"owner/CALL-PLAN-01.json",
           OWNER/"worker/ATTEMPT-01.json",OWNER/"worker/TOOL-RETURN-01.json",OWNER/"public/source-01.json"]
    skill=Path(SKILL["root"])
    paths += [skill/"ENROLLMENT.json",skill/"INPUT-01.json",skill/"SKILL-01-CELL-RECEIPT.json"]
    for directory in ("data","custody"):
        paths += sorted((skill/directory).rglob("*"))
    return {str(path):{"bytes":path.stat().st_size,"sha256":sha(path.read_bytes())} for path in paths if path.is_file()}
def current_state(cell):
    return [sha((cell.root/"state/JOURNAL.bin").read_bytes()),sha((cell.root/"custody/WITNESS.bin").read_bytes())]
def invoke(cell,mode,operation,path,expected=True):
    try:
        value=cell.invoke(mode,operation,path)
    except ValueError as error:
        if expected: raise
        return {"refused":True,"error":str(error)}
    if not expected:
        raise AssertionError("the native verifier accepted an invalid observation")
    return value
def main():
    ROOT.mkdir(mode=0o700)
    started=time.monotonic_ns()
    cpu=time.process_time_ns()
    child_before=resource.getrusage(resource.RUSAGE_CHILDREN)
    record={"schema":"hepta.skill-verifier.actual-cross-owner-qualification.v1",
            "skill_source":"bb06297c2efaf3d74754c816883644139bc4f10d",
            "verifier_source":"7b03283138e83ef9b6cb303a9484ea6d881d5a8b",
            "verifier_product":PRODUCT,"skill_owner":SKILL,"new_scientific_samples":0,
            "new_training_rows":0,"adoption":"NO_ADOPTION","qualification_passed":False}
    try:
        for name in ("binary","helper","bridge"):
            if sha(Path(PRODUCT[name+"_path"]).read_bytes()) != PRODUCT[name+"_sha256"]:
                raise ValueError("fixed verifier product changed")
        if sha(Path(SKILL["binary_path"]).read_bytes()) != SKILL["binary_sha256"]:
            raise ValueError("fixed Skill executable changed")
        if sha((Path(SKILL["root"])/"ENROLLMENT.json").read_bytes()) != SKILL["enrollment_sha256"]:
            raise ValueError("fixed original Skill enrollment changed")
        sources=read(Path("/home/qian-qi/hepta-ordinary-model-inputs-5acb-20261208-v1/INPUTS.json"))["owner_sources"]
        before=source_snapshot()
        save(ROOT/"SOURCE-BEFORE.json",before)
        normal=VerificationCell(ROOT/"normal",OWNER,sources,PRODUCT,SKILL)
        first=normal.verify(1)
        if first["drive_q24"] != [1<<24,-(1<<24),1<<24,0,0]:
            raise ValueError("the independent observation does not match the actual current read")
        proof=first["observation"]["skill_replay_proof"]
        if (proof["actual_owner_calls_during_replay"]!=0
                or proof["skill_state_sha256_before"]!=proof["skill_state_sha256_after"]
                or proof["request_id"]!=read(Path(SKILL["root"])/"SKILL-01-CELL-RECEIPT.json")["effect"]["request_id"]):
            raise ValueError("the actual Skill cold proof differs")
        prior=current_state(normal)
        normal_replay=invoke(normal,"replay","verify-01",normal.root/"INPUT-01.json")
        if (normal_replay["observer_calls"]!=0 or normal_replay["readbacks"]!=0
                or normal_replay["checkpoint_after"]!=first["checkpoint_after"] or current_state(normal)!=prior):
            raise ValueError("normal Verifier replay changed its original state")
        cold=VerificationCell(ROOT/"cold",OWNER,sources,PRODUCT,SKILL)
        input_bytes=(normal.root/"INPUT-01.json").read_bytes()
        save(cold.root/"INPUT-01.json",input_bytes)
        pending=invoke(cold,"admit","verify-01",cold.root/"INPUT-01.json")
        if pending["observer_calls"]!=1 or pending["readbacks"]!=0 or pending["committed"]:
            raise ValueError("the original observation did not enter durable pending state")
        recovered=invoke(cold,"recover","verify-01",cold.root/"INPUT-01.json")
        if (recovered["observer_calls"]!=0 or recovered["readbacks"]!=1
                or recovered["current_sequence"]!=1 or recovered["drive_q24"]!=first["drive_q24"]
                or recovered["act_granted"] or recovered["qualified_risk"] is not None):
            raise ValueError("cold Verifier recovery differs")
        prior=current_state(cold)
        cold_replay=invoke(cold,"replay","verify-01",cold.root/"INPUT-01.json")
        if cold_replay["observer_calls"] or cold_replay["readbacks"] or current_state(cold)!=prior:
            raise ValueError("cold historical verification repeated an observation")
        negative=[]
        for name in ("changed-skill-owner","changed-skill-receipt","changed-plan","old-receipt-next-index"):
            cell=VerificationCell(ROOT/name,OWNER,sources,PRODUCT,SKILL)
            request=json.loads(input_bytes)
            if name=="changed-skill-owner":
                request["skill_owner"]["root"]=str(ROOT/"unregistered-skill")
            elif name=="changed-skill-receipt":
                request["skill_receipt_sha256"]="00"*32
            elif name=="changed-plan":
                request["plan_sha256"]="00"*32
            else:
                request["index"]=2
            path=cell.root/"NEGATIVE.json"
            save(path,request)
            result=invoke(cell,"step",name,path,False)
            negative.append({"case":name,**result})
        after=source_snapshot()
        save(ROOT/"SOURCE-AFTER.json",after)
        if after!=before:
            raise ValueError("cross-owner verification changed an original Skill or SQL source")
        completions=[]
        for path in sorted(ROOT.rglob("*.completion.json")):
            item=read(path)
            completions.append({"path":str(path.relative_to(ROOT)),**item})
        native=[item for item in completions if "pid" in item]
        skill_replays=[item for item in completions if ".skill-replay." in item["path"]]
        if (len(native)!=15 or len(skill_replays)!=2
                or any(item["return_code"]!=0 or item["timed_out"] for item in skill_replays)):
            raise ValueError("actual native process accounting differs")
        record.update({"qualification_passed":True,"normal_commits":1,"cold_commits":1,"cold_recoveries":1,
                       "verifier_historical_replays":2,"negative_cases":negative,
                       "actual_verifier_native_processes":len(native),"actual_skill_cold_replays":len(skill_replays),
                       "successful_source_observations":2,"new_sql_owner_calls":0,"new_sql_writes":0,
                       "original_source_bytes_unchanged":True,"normal_result":first,
                       "cold_result":recovered,"native_completions":completions})
    except BaseException:
        record["failure"]=traceback.format_exc()
        raise
    finally:
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        record["children_cpu_seconds"]=after.ru_utime+after.ru_stime-child_before.ru_utime-child_before.ru_stime
        record["parent_cpu_ns"]=time.process_time_ns()-cpu
        record["wall_ns"]=time.monotonic_ns()-started
        save(ROOT/"RESULT.json",record)
        print(json.dumps({k:v for k,v in record.items() if k not in ("normal_result","cold_result","native_completions")},sort_keys=True),flush=True)
if __name__=="__main__":main()
