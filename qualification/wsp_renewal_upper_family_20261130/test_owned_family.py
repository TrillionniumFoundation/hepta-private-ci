"""Manufactured complete owners/observations; no actual model or provider evidence."""
from contextlib import ExitStack
import copy,io,json,os,struct,sys,tempfile,time,unittest,zipfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import cell_archive,cell_owned_prior
import cloud_collection as C
import draw_inputs as I
import family_result as F
import run_family as N
from test_cell_owned_prior import fixture as owner_fixture

enc=lambda x:C.canonical(x)+b"\n"
word=lambda v:struct.pack("<d",v).hex()


def fixture(tiny=False):
    raw=enc(dict(status="FROZEN_FOR_ONE_STUDY",resource_admission=dict(sha256="a"*64)))
    original=enc(dict(mean_improvement_threshold=1e-8,maximum_selection_world_loss=.05))
    p=dict(cloud_protocol=C.pin(raw),original_protocol=C.pin(original),
        readback_source_contract=dict(local_sources={"_entry":"b"*64}))
    family=dict(scientific_protocol=C.pin(raw),cohort_sha256="c"*64,worlds_sha256="d"*64,
        entropy_table_sha256="e"*64,source_bundle=dict(sha256="f"*64),
        original_four_codes=[C.pin(("code"+str(i)).encode()) for i in range(4)])
    docs={}
    for i,(fit,domain) in enumerate(F.STRATA):
        h=dict(protocol_sha256=C.pin(raw)["sha256"],resource_admission_sha256="a"*64,
            **{k:family[k] for k in ("cohort_sha256","worlds_sha256","entropy_table_sha256","source_bundle")})
        status=enc(dict(job_id="job"+str(i),state="succeeded",cloud_execution_stopped=True,
            endpoint="endpoint"+str(i),kernel_id="kernel"+str(i),session_id="session"+str(i),
            code_sha256=family["original_four_codes"][i]["sha256"]))
        contract=dict(account_email_sha256="1"*64,resource_admission_sha256="a"*64,
            provision_key="provision"+str(i),submission_key="submission"+str(i),
            receipts=dict(status=C.pin(status)),fetches=dict(fixture=True))
        collection=dict(original_receipts={k:contract[k] for k in ("receipts","fetches")},
            artifacts={},local_consistency_complete=True)
        collection["record_sha256"]=C.pin(C.canonical(collection["original_receipts"]))["sha256"]
        worlds=[]
        for j in range(512):
            values=(1.,1.+(2.**-52 if j%2 else 0.),.5) if tiny else (0.,1.,-.1)
            worlds.append(dict(index=j,utility_f64_le_hex=dict(zip(F.ARMS,map(word,values))),
                differences_f64_le_hex={a:word(v-values[0]) for a,v in zip(F.ARMS[1:],values[1:])}))
        s=dict(schema="hepta-upper-retained-stratum-v1",fit=fit,domain=domain,complete_worlds=512,
            actual_new_model_calls=0,actual_new_policy_DPs=0,actual_new_entropy=0,
            original_code=family["original_four_codes"][i],original_job_header=h,
            original_collection_receipt_sha256=collection["record_sha256"],artifacts={},world_readbacks=worlds,
            differences_f64_le_hex={a:[w["differences_f64_le_hex"][a] for w in worlds] for a in F.ARMS[1:]},
            original_science_final_cost=dict(cpu_seconds=1.,wall_seconds=2.),original_science_work={},numerical_capsule={})
        seal=dict(schema="hepta-upper-owned-retained-stratum-v1",ordinal=i,fit=fit,domain=domain,
            stratum=C.pin(enc(s)),family=family,complete_worlds=512,all_original_artifacts_verified=True,
            collection_record_sha256=collection["record_sha256"],original_direct_receipts=collection["original_receipts"])
        members={"RETAINED_SEAL.json":enc(seal),"STRATUM.json":enc(s),"DIRECT_COLLECTION.json":enc(collection),
            "DIRECT_CONTRACT.json":enc(contract),"PROVIDER/status.json":status}
        pp=dict(status="FROZEN_FOR_ONE_STUDY",ordinal=i,cloud_protocol=C.pin(raw),direct_contract=C.pin(enc(contract)),
            local_sources={"_entry":dict(sha256="b"*64)})
        receipt=dict(schema="hepta-upper-retained-readback-job-v1",result=seal,original_work=dict(head=0),
            entropy_calls=0,jobs_submitted=0,work={},sources=dict(prerequisites={}))
        docs[str(i)]=(dict(original_final_sha256=str(i)*64),receipt,members,pp)
    return docs,p,raw,original


def exercise(root,bad=False):
    docs,p,cloud,original=fixture();study=root/"study";study.mkdir();work=root/"work";work.mkdir()
    auth=root/"authority.py";auth.write_text("# fixture\n")
    oldlaunch,_,_,_,owner,_=owner_fixture()
    ep={k:owner[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")}
    p.update(status="FROZEN_FOR_ONE_STUDY",priors={str(i):{} for i in range(4)},execution_profile=ep,
        mxcsr_sha256="fixture",transport={},local_sources={"_entry":dict(sha256=C.pin(Path(N.__file__).read_bytes())["sha256"])},
        research_dependencies={"cell_authority":dict(path="authority.py",sha256=C.pin(auth.read_bytes())["sha256"])})
    (root/"CLOUD").write_bytes(cloud);(root/"ORIGINAL_PROTOCOL.json").write_bytes(original)
    locations={"_cloud_protocol":(root/"CLOUD",C.pin(cloud)["sha256"])}
    protocol=enc(p);psha=C.pin(protocol)["sha256"];(study/"DRIVER_PROTOCOL.json").write_bytes(protocol)
    origin=dict(monotonic=time.monotonic(),cpu_before_download=0,pid=1)
    staging=enc(dict(origin=origin,work=dict(member_writes=178)));(root/"STAGING").write_bytes(staging)
    config=dict(job_index=1,output=str(work/"attempt"),artifacts=str(work),data=str(root),objects=str(root),pinned=str(root),
        profile_receipt="fixture",priors={},staging_receipt=dict(path=str(root/"STAGING"),**C.pin(staging)),
        current_request=str(root/"REQUEST"),current_launch=str(root/"LAUNCH"))
    request=dict(schema="hepta-fixed-b-owned-request-v1",mode="scientific",job_index=1,owned_root=str(root),
        study_protocol_sha256=psha,driver=dict(path=str(study/"run_family.py"),sha256=p["local_sources"]["_entry"]["sha256"]),
        entry=dict(sha256=ep["entry_source_sha256"]),launcher=dict(sha256=ep["launcher_source_sha256"]),
        profile=dict(sha256=ep["profile_sha256"]),config=config)
    rr=enc(request);Path(config["current_request"]).write_bytes(rr);st=root.stat()
    launch=dict(C.decode(oldlaunch),request_sha256=C.pin(rr)["sha256"],study_protocol_sha256=psha,
        parent_pid=os.getppid(),owned_directory_identity=[st.st_dev,st.st_ino])
    Path(config["current_launch"]).write_bytes(enc(launch))
    if bad:
        r=docs["2"][1];r["result"]=dict(r["result"],family=dict(r["result"]["family"],cohort_sha256="2"*64))
        docs["2"][2]["RETAINED_SEAL.json"]=enc(r["result"])
    modules=dict(upper_cohort=NS(decode=C.decode),draw_inputs=I,family_result=F,cell_archive=cell_archive,
        value_graph=NS(WORK=dict(head=0,hidden=0,DP=0)),
        cell_profile=NS(verify=lambda *a:dict(boot_id_sha256=owner["boot_id_sha256"])))
    authority=NS(verify_origin=lambda _:None,process_cpu=lambda:.01,authenticate=lambda *a:locations,
        import_verified=lambda _:modules,numeric_profile=lambda *a:({},lambda:None),same_runtime=lambda a,b:a==b,
        verify_input_objects=lambda *a:[])
    with ExitStack() as stack:
        stack.enter_context(patch.dict(sys.modules));sys.modules.pop("cell_authority",None)
        stack.enter_context(patch.object(N,"ROOT",study));stack.enter_context(patch.object(F,"prior",side_effect=lambda n,*a:docs[n]))
        stack.enter_context(patch.object(N.importlib.util,"spec_from_file_location",return_value=NS(loader=NS(exec_module=lambda _:None))))
        stack.enter_context(patch.object(N.importlib.util,"module_from_spec",return_value=authority))
        stack.enter_context(patch.object(N.resource,"getrlimit",return_value=(32<<20,32<<20)))
        for obj,name in ((N.resource,"setrlimit"),(N.signal,"signal"),(N.signal,"setitimer")):stack.enter_context(patch.object(obj,name))
        try:result=N.execute(config,origin,psha)
        except RuntimeError:result=None
    return result,work


class FamilyControls(unittest.TestCase):
    def test_all_four_owned_result_and_statistics_without_science(self):
        with tempfile.TemporaryDirectory() as t:
            result,work=exercise(Path(t));self.assertTrue(result["summary"]["qualified_before_summary_write"])
            r=C.decode((work/"attempt/FAMILY_RESULT.json").read_bytes())
            self.assertTrue(r["primary"]["all_eight_primary_tests_pass"]);self.assertEqual(r["complete_worlds"],2048)
            self.assertTrue(all(x[F.ARMS[2]]["bad_tail_count"]==512 for x in r["empirical"].values()))
    def test_wrong_third_family_keeps_two_prefixes_without_statistics(self):
        with tempfile.TemporaryDirectory() as t:
            result,work=exercise(Path(t),True);self.assertIsNone(result)
            receipt=C.decode((work/"attempt/JOB_RECEIPT.json").read_bytes())
            prefix=C.decode((work/"attempt/VERIFIED_STRATUM_PREFIX.json").read_bytes())
            self.assertEqual(len(prefix["strata"]),2);self.assertNotIn("exact_tests",receipt["work"]["family"])
            self.assertFalse((work/"attempt/FAMILY_RESULT.json").exists())
    def test_original_delta_of_means_is_not_mean_of_paired_words(self):
        docs,p,raw,original=fixture(True);result=F.evaluate(docs,p,raw,original,{},lambda:None,[])
        s=result["empirical"]["11/IID"][F.ARMS[1]]
        self.assertEqual(s["original_delta_of_means"],0.);self.assertEqual(s["paired_mean_difference"],2.**-53)
        docs["3"][2]["PROVIDER/status.json"]=docs["2"][2]["PROVIDER/status.json"]
        with self.assertRaises(ValueError):F.evaluate(docs,p,raw,original,{},lambda:None,[])
    def test_original_owner_requires_narrow240_limit_and_whole_members(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);launch,final,zipped,summary,expected,previous=owner_fixture()
            protocol=dict(execution_profile={k:expected[k] for k in ("profile_sha256","launcher_source_sha256","entry_source_sha256","limits")})
            pr=enc(protocol);psha=C.pin(pr)["sha256"];(root/"protocol").write_bytes(pr)
            ll=C.decode(launch);ll["study_protocol_sha256"]=psha;launch=enc(ll);final["launch_sha256"]=C.pin(launch)["sha256"]
            receipt=enc(dict(completion="NORMAL_COMPLETION",error=None,protocol_sha256=psha))
            output=io.BytesIO()
            with zipfile.ZipFile(output,"w") as z:z.writestr("JOB_RECEIPT.json",receipt);z.writestr("ATTEMPT_LEDGER.json",previous["ledger_bytes"]);z.writestr("STRATUM.json",b"{}")
            blobs=dict(launch=launch,archive=output.getvalue(),summary=summary,receipt=receipt,ledger=previous["ledger_bytes"])
            final["scientific_artifacts"]={k:C.pin(blobs[v]) for k,v in zip(cell_owned_prior.ARTIFACTS,("archive","summary","receipt","ledger"))}
            for cpu in (200.,240.01):
                final["scientific_cpu_seconds"]=cpu;blobs["status"]=enc(final)
                for k,v in blobs.items():(root/k).write_bytes(v)
                spec=dict(protocol=C.pin(pr),request_sha256=expected["request_sha256"],
                    artifacts={k:C.pin(v) for k,v in blobs.items()},members={"STRATUM.json":C.pin(b"{}")})
                args=("0",dict(priors={"0":{k:str(root/k) for k in blobs}}),dict(priors={"0":spec}),
                    {"_0_protocol":(root/"protocol",psha)},{"cell_owned_prior":cell_owned_prior},
                    dict(boot_id_sha256=expected["boot_id_sha256"]),{},lambda:None)
                if cpu<240:self.assertEqual(F.prior(*args)[2]["STRATUM.json"],b"{}")
                else:
                    with self.assertRaises(ValueError):F.prior(*args)


if __name__=="__main__":unittest.main()
