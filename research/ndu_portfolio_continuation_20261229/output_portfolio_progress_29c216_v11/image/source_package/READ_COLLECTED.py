"""Read complete collected byte evidence. No Torch, model, producer, or arithmetic reader import."""
import argparse,os,signal,sys,traceback
from pathlib import Path
import nir_io as I
import cloud_contract as K
import cloud_inputs as A
from cloud_storage import Clock,Archive,create

def main():
    clock=Clock(K.CHILD_LIMITS["reader"]);out=None;rows={};passed=False;result=None;error=None;source_before=None
    try:
        clock.setup()
        ap=argparse.ArgumentParser();ap.add_argument("--outputs",required=True);ap.add_argument("--out",required=True)
        ap.add_argument("--source-manifest",required=True);args=ap.parse_args()
        source=Path(__file__).resolve().parent;source_before=I.source_snapshot(source,args.source_manifest)
        outputs=Path(args.outputs);art=outputs/"artifacts";out=Path(args.out)
        I.require(outputs.is_absolute() and outputs==outputs.resolve() and out.is_absolute() and out==out.absolute(),"Absolute collected paths")
        I.new_directory(out)
        expected=set(K.ARTIFACTS)|set(K.PLATFORM_ARTIFACTS)
        I.require({p.name for p in art.iterdir()}==expected and len(expected)<=32,"Full official artifact namespace")
        bodies={};total=0
        for n in sorted(expected):
            raw,p=I.read(art/n,4<<20);total+=len(raw);I.require(total<=96<<20,"Official total artifact cap")
            rows["artifacts/"+n]=p;bodies[n]=raw
        final=I.parse(bodies["OWNER_FINAL.json"]);start=I.parse(bodies["OWNER_STARTED.json"]);failure=I.parse(bodies["OWNER_FAILURE.json"])
        I.require(final["schema"]==K.PROFILE+".owner-final" and final["task"]==K.TASK and final["passed"] is True
                  and final["source_manifest_sha256"]==args.source_manifest and final["error"] is None
                  and failure["passed"] is True and failure["failure"] is None,"Actual complete owner result")
        I.require(set(final["artifacts"])==set(K.ARTIFACTS)-{"OWNER_FINAL.json"},"Owner whole artifact map")
        for n,p in final["artifacts"].items():I.require(I.exact(p,I.pin(bodies[n])),"Every declared artifact complete bytes")
        I.require(I.exact(final["clock"]["limits"],K.OWNER_LIMITS),"Owner original finite limits")
        plan_raw=bodies["ROOT_PLAN.original.json"];plan=I.parse(plan_raw)
        producer=Archive(art,"producer",final["roles"]["producer"]["manifest"])
        reader=Archive(art,"reader",final["roles"]["reader"]["manifest"])
        try:
            for role,a in (("producer",producer),("reader",reader)):
                I.require(a.m["source_manifest_sha256"]==args.source_manifest and I.exact(a.m["root_plan"],I.pin(plan_raw)),"Both same source/plan")
                req=I.parse(a.bodies["REQUEST.json"]);process=I.parse(a.bodies["PROCESS.json"])
                life=I.parse(bodies[role+".lifecycle.json"])
                I.require(req["role"]==role and req["source_manifest_sha256"]==args.source_manifest
                          and a.bodies["ROOT_PLAN.original.json"]==plan_raw,"Actual role request")
                I.require(life["schema"]==K.PROFILE+".owned-child" and life["role"]==role
                          and type(life["pid"]) is int and life["pid"]>0 and I.exact(life["pid"],req["pid"])
                          and I.exact(life["argv"][1:],["-E","-s","-B","-u"]+req["argv"])
                          and life["argv"][0]==req["executable"] and life["owned_process_reaped"] is True
                          and type(life["exit_code"]) is int and life["exit_code"]==0 and life["complete_streams"] is True
                          and type(life["retry_count"]) is int and life["retry_count"]==0 and life["error"] is None,"Whole owned lifecycle")
                I.require(I.exact(life["child_limits"],K.CHILD_LIMITS[role]) and I.exact(process["clock"]["limits"],K.CHILD_LIMITS[role])
                          and process["passed"] is True and type(process["exit_code"]) is int and process["exit_code"]==0,"Actual role resource outcome")
                I.require(set(life["streams"])=={"stdout","stderr"},"Both role streams")
                for label,row in life["streams"].items():
                    I.require(set(row)=={"bytes","sha256","seen","stored","complete"} and all(type(row[k]) is int for k in ("bytes","seen","stored"))
                              and 0<=row["bytes"]==row["seen"]==row["stored"]<=K.LOG_BYTES and row["complete"] is True
                              and I.exact(I.pin(bodies[role+"."+label+".log"]),{k:row[k] for k in ("bytes","sha256")}),"Full role stream original")
                before=I.parse(a.bodies["SOURCE_BEFORE.json"]);after=I.parse(a.bodies["SOURCE_AFTER.json"])
                I.require(I.exact(before,after) and before["manifest_sha256"]==args.source_manifest,"Role source stable")
                own={r["relative"]:{k:r[k] for k in ("bytes","sha256")} for r in before["members"]}
                current={r["relative"]:{k:r[k] for k in ("bytes","sha256")} for r in source_before["members"]}
                I.require(I.exact(own,current),"Collected full cloud sources equal current frozen reader source")
                members=A.package(a.bodies["SOURCE_ORIGINALS.zip"],args.source_manifest)
                I.require(set(members)==set(own) and all(I.exact(I.pin(b),own[n]) for n,b in members.items()),"Full source original archive")
                A.checked_plan(plan_raw,a.bodies["SOURCE_ORIGINALS.zip"],members["COLAB_ENTRY.py"])
                I.require(I.exact(I.parse(a.bodies["CLOUD_INPUT_BEFORE.json"]),I.parse(a.bodies["CLOUD_INPUT_AFTER.json"])),"Each complete private input generation")
                I.require(I.exact(final["roles"][role]["logical"],a.m["logical"])
                          and I.exact(final["roles"][role]["result"],I.pin(a.bodies["RESULT.json"])),"Final complete role result")
            binding=bodies["MECHANICAL_BINDING.json"];bd=I.parse(binding)
            I.require(reader.bodies["MECHANICAL_BINDING.original.json"]==binding
                      and I.exact(bd["producer_lifecycle"],I.pin(bodies["producer.lifecycle.json"]))
                      and I.exact(bd["producer_manifest"],I.pin(bodies["producer.manifest.json"]))
                      and bd["rule_preapproved"] is True and bd["future_root_observation_claimed"] is False,"Actual mechanical rule binding")
            saved=I.parse(reader.bodies["RESULT.json"])
            I.require(saved["passed"] is True and saved["model_reexecution_here"] is False
                      and saved["checkpoint_deserialization_here"] is False and saved["negative_quality_results_preserved"] is True,"Independent saved outcome")
            for label in ("stdout","stderr"):
                I.require(reader.bodies["PRODUCER_"+label+".original.log"]==bodies["producer."+label+".log"],"Saved full producer stream join")
            I.require(reader.bodies["PRODUCER_LIFECYCLE.original.json"]==bodies["producer.lifecycle.json"],"Saved full producer lifecycle join")
            att=I.parse(bodies["hepta-input-attestation.json"]);res=I.parse(bodies["hepta-process-resources.json"])
            before_att=I.parse(producer.bodies["INPUT_ATTESTATION.before.original.json"])
            I.require(att["all_file_bytes_unchanged_after_child"] is True
                      and I.exact({k:v for k,v in att.items() if k!="all_file_bytes_unchanged_after_child"},
                                  {k:v for k,v in before_att.items() if k!="all_file_bytes_unchanged_after_child"}),"Actual official input after-check")
            I.require(bodies["hepta-process-resources.json"]==producer.bodies["PROCESS_RESOURCES.original.json"]
                      and I.exact(res["profile"],K.PROCESS_PROFILE),"Official resource original")
            source_observation=I.parse(bodies["OWNER_SOURCE_BEFORE_AFTER.json"])
            I.require(source_observation["all_equal"] is True and I.exact(source_observation["before"],source_observation["after"])
                      and I.exact(source_observation["inputs_before"],source_observation["inputs_after"])
                      and I.exact(source_observation["entry_before"],source_observation["entry_after"]),"Owner complete source/input/entry stability")
            result=dict(schema=K.PROFILE+".collected-readback",passed=True,source_manifest_sha256=args.source_manifest,
                artifacts=len(bodies),artifact_bytes=total,producer_result=I.pin(producer.bodies["RESULT.json"]),
                independent_saved_result=I.pin(reader.bodies["RESULT.json"]),exact_saved_arithmetic=I.pin(reader.bodies["SAVED_ARITHMETIC.json"]),
                all_parts_members_crc_sha_eof_checked=True,original_model_reexecuted_here=False,
                arithmetic_recomputed_here=False,external_scheduler_and_owned_release_verified_here=False,
                root_actual_admission=None,scope="Full byte/source/owned-role joins. Root separately admits H/router/owned release originals.")
        finally:producer.close();reader.close()
        for n,p in (("ROUTER_RECEIPT.original.json",outputs/"router-receipt.json"),
                    ("CLOUD_STDOUT.original.log",outputs/"logs/stdout.log"),("CLOUD_STDERR.original.log",outputs/"logs/stderr.log")):
            raw,meta=I.read(p,1<<20);rows[n]=meta;create(out/n,raw,1<<20)
        after=I.source_snapshot(source,args.source_manifest);I.require(I.exact(source_before,after),"Current collector source stable")
        create(out/"ROOT_PLAN.original.json",plan_raw,64<<10)
        create(out/"SOURCE_BEFORE_AFTER.json",I.jb(dict(before=source_before,after=after)),256<<10)
        create(out/"READSET.json",I.jb(rows),256<<10);passed=True
    except BaseException as exc:
        clock.close();error=dict(type=type(exc).__name__,message=str(exc)[:4096],traceback=traceback.format_exc()[-32768:])
        sys.stderr.write(traceback.format_exc())
    finally:
        clock.close()
        if out is not None and out.exists():
            try:create(out/"RESULT.json",I.jb(dict(passed=passed,result=result,failure=error,clock=clock.record())),256<<10)
            except BaseException:passed=False
    return 0 if passed else 1
if __name__=="__main__":raise SystemExit(main())

