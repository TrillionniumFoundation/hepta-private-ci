"""Metadata preparation only: exact uploads -> fresh canonical private inputs and CLI normals."""
import argparse,os,signal,stat,sys,traceback,hashlib
from pathlib import Path
import nir_io as I
import cloud_contract as K
import cloud_inputs as A
from cloud_storage import Clock,create
LIMITS=dict(work_seconds=60,close_seconds=30,absolute_seconds=90,cpu_soft=30,cpu_hard=45,address_space_bytes=256<<20,file_bytes=4<<20)
CLI="/home/qian-qi/.local/bin/hepta-compute"
CLI_PIN=dict(bytes=470,sha256="26bb41693eac8fafa188d1eb737efb6bedc63b1a3b9e11af7e43ce4f95a73dd8")
def normal(args,suffix,seconds,memory=1<<30,exe=CLI):
    return dict(host="rog",executable=exe,args=args,cwd="/home/qian-qi",idempotency_key=K.TASK+"-"+suffix,
                timeout_seconds=seconds,cpu_quota_percent=100,memory_max_bytes=memory,nice=15)
def main():
    clock=Clock(LIMITS);root=K.ROG_ROOT;out=None;reserved=(0,frozenset());passed=False;error=None;result=None
    def put(relative,body,cap=4<<20):
        nonlocal reserved
        total,names=reserved
        I.require(relative not in names and len(body)<=cap and total+len(body)<=8<<20 and len(names)<24,"Nonrefunded preparation cap")
        reserved=(total+len(body),names|{relative});return create(out/relative,body,cap)
    try:
        clock.setup()
        p=argparse.ArgumentParser();p.add_argument("--source-manifest",required=True);p.add_argument("--source-zip-sha256",required=True);p.add_argument("--root-plan-sha256",required=True)
        args=p.parse_args();source=Path(__file__).resolve().parent
        I.require(source==root/"source_package","Fixed new installed source")
        before=I.source_snapshot(source,args.source_manifest)
        z,zm=I.read(root/"SOURCE_ORIGINALS.zip",K.SOURCE_CAP);I.require(zm["sha256"]==args.source_zip_sha256,"Installed ZIP pin")
        A.package(z,args.source_manifest)
        cli,cm=I.read(CLI,1024,CLI_PIN)
        stage=root/"upload_staging";expected=set(K.PRIVATE_PARTS)|{"ROOT_PLAN.json"};entries=list(stage.iterdir())
        I.require(len(entries)<=36 and expected<=set(x.name for x in entries),"Bounded complete upload stage")
        locks={};payloads={};tokens={}
        for x in entries:
            s=x.lstat();I.require(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_uid==os.geteuid() and not s.st_mode&0o077,"Private single-link stage")
            if x.name in expected:
                cap=64<<10 if x.name=="ROOT_PLAN.json" else 3<<20
                body,meta=I.read(x,cap,K.PRIVATE_PARTS.get(x.name));payloads[x.name]=body;tokens[x.name]=meta
            else:
                I.require(x.name.startswith(".hepta-lock-"),"Unknown extra stage object")
                body,meta=I.read(x,0);I.require(body==b"","Only empty provider side lock");locks[x.name]=meta
        plan_raw=payloads["ROOT_PLAN.json"];I.require(I.sha(plan_raw)==args.root_plan_sha256,"Full actual approved root plan")
        entry=I.read(source/"COLAB_ENTRY.py",K.SOURCE_CAP)[0];plan=A.checked_plan(plan_raw,z,entry)
        I.require(plan["source_manifest_sha256"]==args.source_manifest,"Exact new MF")
        whole=payloads["IMAGE_PRIVATE.part00"]+payloads["IMAGE_PRIVATE.part01"]
        I.require(I.exact(I.pin(whole),{k:__import__("nir_contract").ARCHIVES["private"][k] for k in ("bytes","sha256")}),"Full input logical ZIP, memory only")
        out=root/"prepared_inputs";I.new_directory(out);I.new_directory(out/"files")
        payloads["CARRIER_SOURCE.zip"]=z
        for name in K.PRIVATE_NAMES:put("files/"+name,payloads[name])
        rows=[dict(name=n,path=str(out/"files"/n),**I.pin(payloads[n])) for n in K.PRIVATE_NAMES]
        private=dict(schema="hepta-private-input-manifest-v1",owning_task=K.TASK,is_private=True,
            license_name="FASHION_MNIST_MIT_PRIVATE_MODEL_RESULTS",total_bytes=sum(x["bytes"] for x in rows),files=rows)
        I.require(private["total_bytes"]<=8<<20 and len(rows)==5 and all(0<x["bytes"]<=4<<20 for x in rows),"Official private caps")
        put("PRIVATE_INPUT_MANIFEST.json",I.jb(private),128<<10)
        argv=["plan","--request-id",K.TASK,"--source",str(source/"COLAB_ENTRY.py"),"--provider","colab","--account",K.ACCOUNT,
          "--accelerator","cpu","--timeout","600","--colab-resource-profile",K.PLATFORM_PROFILE,
          "--colab-private-inputs-cpu600-v1","--private-input-manifest",str(out/"PRIVATE_INPUT_MANIFEST.json")]
        for n in K.ARTIFACTS:argv+=["--artifact",n]
        norms={"PLAN":normal(argv,"plan-once",1800),"EXECUTE":normal(["execute","--request-id",K.TASK],"execute-once",1800),
               "INSPECT":normal(["inspect","--request-id",K.TASK],"inspect",180),
               "COLLECT":normal(["collect","--request-id",K.TASK,"--max-bytes",str(96<<20)],"collect",900)}
        output=Path("/home/qian-qi/.local/state/hepta-compute/jobs")/hashlib.sha256(K.TASK.encode()).hexdigest()/"outputs"
        norms["READ_COLLECTED"]=normal(["-E","-s","-B","-u",str(source/"READ_COLLECTED.py"),"--outputs",str(output),
            "--out",str(root/"collected_readback_v1"),"--source-manifest",args.source_manifest],"read-collected-once",180,1<<30,"/usr/bin/python3")
        for label,n in norms.items():put("NORMAL_"+label+".json",I.jb(n),64<<10)
        after=I.source_snapshot(source,args.source_manifest);I.require(I.exact(before,after),"Preparation source stable")
        for n,meta in tokens.items():I.require(I.exact(I.read(stage/n,4<<20)[1],meta),"Whole upload generation unchanged")
        result=dict(schema=K.PROFILE+".prepared",passed=True,source_before=before,source_after=after,source_archive=zm,cli=cm,
            input_tokens=tokens,provider_locks_recorded_not_removed=locks,private_manifest=private,
            request_id=K.TASK,official_account=K.ACCOUNT,execution_performed=False,future_actual=None,reservation_refunds=0)
        put("RESULT.json",I.jb(result),256<<10);passed=True
    except BaseException as exc:
        clock.close();error=dict(type=type(exc).__name__,message=str(exc)[:4096],traceback=traceback.format_exc()[-32768:])
        if out is not None and out.exists():
            try:put("FAILED_PREFIX.json",I.jb(dict(failure=error,reserved_bytes=reserved[0],reserved_names=sorted(reserved[1]),clock=clock.record())),128<<10)
            except BaseException:pass
        sys.stderr.write(traceback.format_exc())
    finally:clock.close()
    return 0 if passed else 1
if __name__=="__main__":raise SystemExit(main())

