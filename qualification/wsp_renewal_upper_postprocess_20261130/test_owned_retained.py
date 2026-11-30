"""New owned readback controls; provider/authentication boundaries are manufactured."""
from contextlib import ExitStack
import copy
import gzip
import os
from pathlib import Path
import sys
import struct
import tempfile
import time
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch
import cell_archive
import cloud_assembly as A
import cloud_collection as C
import direct_collection as D
import draw_inputs as I
import retained_batch as R
import retained_inputs as B
import run_retained as N
import upper_cohort as U
from test_cloud_assembly import fixture as assembly_fixture
from test_direct_collection import fixture as direct_fixture,repin
from test_retained_batch import batch_fixture
from test_cell_owned_prior import fixture as owner_fixture

encode=lambda v:C.canonical(v)+b"\n"


def original_family():
    f=assembly_fixture();c,p,t,d=map(U.decode,(f["cohort_raw"],f["protocol_raw"],f["worlds_raw"],f["draw_raw"]))
    for fit in (11,23):
        raw=gzip.compress(C.canonical(dict(fixture=fit)),mtime=0);f["parents"][fit]=raw;p["cases"][str(fit)]["parent"]=C.pin(raw)
        for row in c["pure_cohort"]["parents"][str(fit)].values():row["model_sha256"]=C.pin(raw)["sha256"]
    f["cohort_raw"]=encode(c);p["cohort"]["sha256"]=C.pin(f["cohort_raw"])["sha256"];f["protocol_raw"]=encode(p)
    t["cohort_sha256"]=C.pin(f["cohort_raw"])["sha256"];f["worlds_raw"]=encode(t)
    d.update(scientific_protocol_sha256=C.pin(f["protocol_raw"])["sha256"],cohort_sha256=t["cohort_sha256"],worlds=C.pin(f["worlds_raw"]))
    f["draw_raw"]=encode(d)
    bundle=U.decode(f["bundle_raw"])
    for row in bundle["files"]:
        if row["path"]=="CLOUD_PROTOCOL.json":row.update(content=f["protocol_raw"].decode(),**C.pin(f["protocol_raw"]))
    f["bundle_raw"]=encode(bundle);f["bundle_location"].update(C.pin(f["bundle_raw"]))
    f["expected"]["pins"]={k:C.pin(f[k+"_raw"] if k!="entropy" else f[k]) for k in f["expected"]["pins"]}
    assembly,codes=A.assemble(**f,work={});araw=encode(assembly)
    cb,db,ab=[dict(original_final_sha256=k*64) for k in ("3","4","5")]
    cm={"COHORT_SEAL.json":f["cohort_raw"],"HISTORY_UNION.json":f["history_raw"],"HEADS.f64":f["heads_raw"],
        **{"PARENT_"+str(k)+".model.json.gz":v for k,v in f["parents"].items()}}
    dm={"DRAW_SEAL.json":f["draw_raw"],"WORLDS_FROZEN.json":f["worlds_raw"],"ENTROPY.bin":f["entropy"]}
    ap=dict(cloud_protocol=C.pin(f["protocol_raw"]),source_bundle=f["bundle_location"],
        bootstrap=dict(sha256=f["expected"]["bootstrap_sha256"]),
        research_dependencies=dict(cloud_assembly=dict(sha256=C.pin(Path(A.__file__).read_bytes())["sha256"])))
    seal=dict(schema="hepta-fixed-upper-owned-four-code-seal-v1",assembly=C.pin(araw),scientific_protocol=ap["cloud_protocol"],
        source_bundle=ap["source_bundle"],all_four_actual_code_bytes_verified=True,
        original_cohort_owner_final_sha256=cb["original_final_sha256"],original_draw_owner_final_sha256=db["original_final_sha256"],
        programs=[dict(ordinal=i,filename="JOB_"+str(i)+".py",**C.pin(codes[str(i)])) for i in range(4)])
    am={"ASSEMBLY.json":araw,"FOUR_CODE_SEAL.json":encode(seal),**{"JOB_"+k+".py":v for k,v in codes.items()}}
    cr=dict(schema="hepta-fixed-upper-cohort-job-v1",result=c)
    dr=dict(schema="hepta-fixed-upper-draw-job-v1",result=d,entropy_calls=1,original_work=dict(head=0),
        protocol_sha256=d["protocol_sha256"],sources=dict(prerequisites=dict(cohort=cb)))
    ar=dict(schema="hepta-fixed-upper-four-code-job-v1",result=seal,original_work=dict(head=0),entropy_calls=0,
        jobs_submitted=0,sources=dict(prerequisites=dict(cohort=cb,draw=db)))
    return dict(cohort=(cb,cr,cm,{}),draw=(db,dr,dm,ap),assembly=(ab,ar,am,ap)),f["protocol_raw"]


def exercise(root,parts,bad_prior=False,stop_after_two=False):
    job,praw,rows,arts,col=copy.deepcopy(parts);job["header"]["resource_admission_sha256"]="a"*64
    retained=root/"retained";retained.mkdir();raw,expected,_,objects=direct_fixture(retained)
    manifest=U.decode(arts["retained/MANIFEST.json"]);manifest["cloud_setup"]["job_header"]=job["header"]
    events=[U.decode(x) for x in arts["retained/LEDGER.jsonl"].splitlines()]
    events[-1]["record"]["cloud_setup"].update(C.pin(C.canonical(manifest["cloud_setup"])))
    arts["retained/MANIFEST.json"]=C.canonical(manifest);arts["retained/LEDGER.jsonl"]=b"".join(encode(x) for x in events)
    body=dict(col["body"],schema="hepta-upper-cloud-body-result-v1",body_completed=True,fit=11,domain="IID",
        complete_worlds=512,cpu_prefix_seconds=.5,wall_prefix_seconds=.5)
    body["retention"]={k:C.pin(arts["retained/"+n])["sha256"] for k,n in
        (("manifest_sha256","MANIFEST.json"),("ledger_sha256","LEDGER.jsonl"))}
    data={**arts,"stdout":encode(body),"stderr":b'{"bootstrap_exit_observed":true,"error":null,"cpu_seconds":1.0,"wall_seconds":2.0}\n'}
    objects["status"]["code_sha256"]=job["code"]["sha256"];objects["inspect_key"]["request"]["code_sha256"]=job["code"]["sha256"]
    for name,blob in data.items():
        item=objects["fetches"][name];Path(item["path"]).write_bytes(blob);item.update(size=len(blob),sha256=C.pin(blob)["sha256"])
        objects["status"]["artifacts"][name].update(size=len(blob),sha256=C.pin(blob)["sha256"])
    raw={k:C.canonical(v) for k,v in objects.items() if k!="fetches"}
    raw["fetches"]={k:C.canonical(v) for k,v in objects["fetches"].items()};repin(raw,expected)
    study=root/"study";study.mkdir();workroot=root/"work";workroot.mkdir();auth=root/"authority.py";auth.write_text("# fixture\n")
    oldlaunch,_,_,_,owner,_=owner_fixture();ep={k:owner[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    p=dict(status="FROZEN_FOR_ONE_STUDY",priors={k:{} for k in ("cohort","draw","assembly")},ordinal=0,
        cloud_protocol=C.pin(praw),direct_contract=C.pin(encode(expected)),execution_profile=ep,mxcsr_sha256="fixture",transport={},
        local_sources={"_entry":dict(sha256=C.pin(Path(N.__file__).read_bytes())["sha256"])},
        research_dependencies={"cell_authority":dict(path="authority.py",sha256=C.pin(auth.read_bytes())["sha256"])})
    (root/"CLOUD").write_bytes(praw);locations={"_cloud_protocol":(root/"CLOUD",C.pin(praw)["sha256"])}
    (root/"CONTRACT").write_bytes(encode(expected));paths={}
    for k,v in raw.items():
        if k!="fetches":path=root/(k+".json");path.write_bytes(v);paths[k]=str(path)
    paths["fetches"]={}
    for i,(k,v) in enumerate(raw["fetches"].items()):
        path=root/("fetch_"+str(i)+".json");path.write_bytes(v);paths["fetches"][k]=str(path)
    protocol=encode(p);psha=C.pin(protocol)["sha256"];(study/"DRIVER_PROTOCOL.json").write_bytes(protocol)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=encode(dict(origin=origin,work=dict(member_writes=178)));(root/"STAGING").write_bytes(staging)
    config=dict(job_index=1,output=str(workroot/"attempt"),artifacts=str(workroot),data=str(root),objects=str(root),
        pinned=str(root),profile_receipt="fixture",priors={},staging_receipt=dict(path=str(root/"STAGING"),**C.pin(staging)),
        current_request=str(root/"REQUEST"),current_launch=str(root/"LAUNCH"),direct_contract=str(root/"CONTRACT"),
        direct_originals=paths,retained=str(retained))
    request=dict(schema="hepta-fixed-b-owned-request-v1",mode="scientific",job_index=1,owned_root=str(root),
        study_protocol_sha256=psha,driver=dict(path=str(study/"run_retained.py"),sha256=p["local_sources"]["_entry"]["sha256"]),
        entry=dict(sha256=ep["entry_source_sha256"]),launcher=dict(sha256=ep["launcher_source_sha256"]),
        profile=dict(sha256=ep["profile_sha256"]),config=config)
    rr=encode(request);Path(config["current_request"]).write_bytes(rr);st=root.stat()
    launch=dict(U.decode(oldlaunch),request_sha256=C.pin(rr)["sha256"],study_protocol_sha256=psha,
        parent_pid=os.getppid(),owned_directory_identity=[st.st_dev,st.st_ino])
    Path(config["current_launch"]).write_bytes(encode(launch))
    def prior(*args):
        if bad_prior:raise ValueError("manufactured original cleanup uncertain")
        return ({},None,None,None)
    original_reader=R.RetainedBatch
    def reader(j,p,r,b,w,budget):
        def limited():
            budget()
            if stop_after_two and w.get("scientific_world_readbacks_completed",0)>=2:raise TimeoutError("manufactured readback interruption")
        return original_reader(j,p,r,b,w,limited)
    modules=dict(upper_cohort=U,draw_inputs=I,direct_collection=D,retained_batch=R,
        retained_inputs=NS(bind=lambda *a:(job,rows,"9"*64,dict(fixture=True))),
        cell_archive=cell_archive,value_graph=NS(WORK=dict(head=0,hidden=0,DP=0)),
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=owner["boot_id_sha256"])))
    authority=NS(verify_origin=lambda _:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda _:modules,numeric_profile=lambda *a:({},lambda:None),same_runtime=lambda a,b:a==b,
        verify_input_objects=lambda *a:[])
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        for obj,name,value in ((N,"ROOT",study),(I,"prior",prior),(R,"RetainedBatch",reader)):
            stack.enter_context(patch.object(obj,name,value))
        stack.enter_context(patch.object(N.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda _:None))))
        stack.enter_context(patch.object(N.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(N.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((N.resource,"setrlimit"),(N.signal,"signal"),(N.signal,"setitimer")):stack.enter_context(patch.object(obj,name))
        try:result=N.execute(config,origin,psha);error=None
        except RuntimeError as exc:result=None;error=str(exc)
    return result,error,workroot,retained


class OwnedRetainedControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.parts=batch_fixture(Path(cls.temp.name))
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_original2048_owned_family_and_wrong_code_rejection(self):
        prior,p=original_family();work={};job,rows,_,family=B.bind(prior,p,0,work,lambda:None)
        self.assertEqual((job["ordinal"],len(U.decode(rows)),work["sealed_rows_checked"]),(0,512,2048))
        self.assertEqual(len(family["original_four_codes"]),4)
        prior["assembly"][2]["JOB_1.py"]+=b"\n"
        with self.assertRaises(ValueError):B.bind(prior,p,0,{},lambda:None)
    def test_owned_complete34_files512_worlds_saved_without_science(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,error,work,_=exercise(Path(tmp),self.parts);self.assertIsNone(error)
            self.assertTrue(result["summary"]["qualified_before_summary_write"])
            receipt=U.decode((work/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertEqual(receipt["work"]["collection"]["retained_file_reads_completed"],34)
            self.assertEqual(receipt["work"]["readback"]["retained_strata_completed"],1)
            self.assertTrue((work/"attempt/RETAINED_SEAL.json").is_file())
            saved=U.decode((work/"attempt/STRATUM.json").read_bytes())
            self.assertEqual(saved["world_readbacks"][0]["utility_f64_le_hex"],
                {a:struct.pack("<d",v).hex() for a,v in zip(A.ARMS,(.25,.375,.125))})
    def test_original_uncertain_owner_precedes_collected_file_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,_,work,_=exercise(Path(tmp),self.parts,bad_prior=True);self.assertIsNone(result)
            receipt=U.decode((work/"attempt/JOB_RECEIPT.json").read_bytes())
            self.assertNotIn("collection",receipt["work"]);self.assertFalse((work/"attempt/RETAINED_SEAL.json").exists())
    def test_failure_preserves_verified_world_prefix_and_original_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            result,_,work,retained=exercise(Path(tmp),self.parts,stop_after_two=True);self.assertIsNone(result)
            prefix=U.decode((work/"attempt/VERIFIED_WORLD_PREFIX.json").read_bytes())
            self.assertGreaterEqual(len(prefix["worlds"]),1);self.assertFalse(prefix["completed"])
            self.assertFalse((work/"attempt/RETAINED_SEAL.json").exists())
            self.assertTrue((retained/"artifacts/retained/GROUP_00.frames").is_file())


if __name__=="__main__":unittest.main()
