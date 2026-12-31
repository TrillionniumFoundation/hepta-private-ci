"""One bounded role. Producer alone imports Torch; reader never imports it."""
import argparse, os, signal, sys, traceback
from pathlib import Path
import nir_io as I
import cloud_contract as K
import cloud_inputs as A
from cloud_storage import Clock,Writer

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",choices=K.ROLE_NAMES,required=True)
    p.add_argument("--source-manifest",required=True)
    p.add_argument("--work",required=True)
    p.add_argument("--binding-sha256")
    args=p.parse_args()
    clock=Clock(K.CHILD_LIMITS[args.role]);writer=None;passed=False;code=1;before=None;inputs_before=None
    try:
        clock.setup()
        source=Path(__file__).resolve().parent;work=Path(args.work)
        I.require(work.is_absolute() and work==work.resolve() and source==work/"source_package"
                  and Path.cwd()==work and str(work).startswith("/content/"),"Unique same-run cloud role placement")
        input_root=Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
        plan_raw,_=I.read(input_root/"ROOT_PLAN.json",64<<10)
        zip_raw,_=I.read(input_root/"CARRIER_SOURCE.zip",K.SOURCE_CAP)
        own=I.read(source/"COLAB_ENTRY.py",K.SOURCE_CAP)[0]
        plan=A.checked_plan(plan_raw,zip_raw,own)
        I.require(plan["source_manifest_sha256"]==args.source_manifest,"Exact source generation")
        before=I.source_snapshot(source,args.source_manifest);inputs_before=A.snapshot_inputs(input_root)
        platform,ar,rr=A.platform_binding(work,inputs_before,own)
        writer=Writer(work,args.role,args.source_manifest,I.pin(plan_raw))
        writer.json("REQUEST.json",dict(schema=K.PROFILE+".role-request",role=args.role,
          source_manifest_sha256=args.source_manifest,root_plan=I.pin(plan_raw),
          argv=sys.argv,executable=sys.executable,pid=os.getpid(),euid=os.geteuid(),work=str(work)))
        writer.put("ROOT_PLAN.original.json",plan_raw);writer.put("SOURCE_ORIGINALS.zip",zip_raw)
        writer.json("SOURCE_BEFORE.json",before);writer.json("CLOUD_INPUT_BEFORE.json",inputs_before)
        writer.json("PLATFORM_AT_START.json",platform)
        writer.put("INPUT_ATTESTATION.before.original.json",ar);writer.put("PROCESS_RESOURCES.original.json",rr)
        if args.role=="producer":
            I.require(args.binding_sha256 is None,"No future reader binding in producer")
            from nir_model_cloud import run
            result=run(source,writer)
            passed=result["observations_complete"] is True
        else:
            I.require(type(args.binding_sha256) is str and len(args.binding_sha256)==64,"Reader actual binding pin")
            binding_raw,bp=I.read(work/"MECHANICAL_BINDING.json",256<<10)
            I.require(bp["sha256"]==args.binding_sha256,"Whole actual mechanical binding")
            writer.put("MECHANICAL_BINDING.original.json",binding_raw)
            from nir_saved_cloud import verify
            result=verify(source,args.source_manifest,work,plan_raw,binding_raw,writer)
            passed=result["passed"] is True
            I.require("torch" not in sys.modules and "nir_model_cloud" not in sys.modules and "image_models" not in sys.modules,
                      "Independent saved process has no model/producer import")
        writer.json("RESULT.json",result);code=0 if passed else 1
    except BaseException as exc:
        clock.close();passed=False;code=1
        if writer is not None:
            try:writer.json("FAILURE.json",dict(type=type(exc).__name__,message=str(exc)[:4096],
                      traceback=traceback.format_exc()[-32768:],model_result_missing="RESULT.json" not in writer.files))
            except BaseException:pass
        sys.stderr.write(traceback.format_exc());sys.stderr.flush()
    finally:
        clock.close()
        if writer is not None:
            try:
                after=I.source_snapshot(Path(__file__).resolve().parent,args.source_manifest)
                inputs_after=A.snapshot_inputs(Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]))
                writer.json("SOURCE_AFTER.json",after);writer.json("CLOUD_INPUT_AFTER.json",inputs_after)
                I.require(I.exact(before,after) and I.exact(inputs_before,inputs_after),"Source/input complete generations unchanged")
            except BaseException as exc:
                passed=False;code=1
                try:writer.json("CLOSE_FAILURE.json",dict(type=type(exc).__name__,traceback=traceback.format_exc()[-32768:]))
                except BaseException:pass
            try:
                writer.json("PROCESS.json",dict(passed=passed,exit_code=code,clock=clock.record(),
                    role=args.role,source_manifest_sha256=args.source_manifest,
                    no_scheduler_attestation_claimed=True,all_writer_reservations_nonrefundable=True))
                manifest=writer.finish(passed)
                sys.stdout.write(I.jb(dict(schema=K.PROFILE+".role-terminal",role=args.role,passed=passed,
                     manifest=I.pin(I.jb(manifest)),logical=manifest["logical"],result=manifest["result"])).decode())
                sys.stdout.flush()
            except BaseException:
                passed=False;code=1
                sys.stderr.write(traceback.format_exc());sys.stderr.flush()
    return code

if __name__=="__main__":
    raise SystemExit(main())

