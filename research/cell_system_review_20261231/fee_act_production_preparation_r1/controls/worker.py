"""One full B3 + production ABI + real typed-caller qualification worker."""
import os
import re
from pathlib import Path
import resource
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import custody as C
import qualification_common as Q
import prepare

def main(capsule,msha):
    started=time.monotonic()
    capsule,manifest,binding,protocol=Q.load_capsule(capsule,msha)
    root=Path(os.environ["ACT_EVIDENCE"]);source=Path(os.environ["ACT_SOURCE"])
    compiler=Path(os.environ["ACT_COMPILER"]);native=Path(os.environ["CODEX_HIA_NATIVE_LIB_DIR"])
    state={"schema":"fee-act.production.worker-result.r0","status":"running","formal_build_invocations":0,
           "raw_caller_started":False,"typed_caller_started":False,"new_samples":0,"owner_calls":0}
    C.save(root/"WORKER_STARTED.json",{"pid":os.getpid(),"ppid":os.getppid(),"schema":state["schema"]})
    # The controller must bind the real original pidfd+cgroup before any command.
    permit=root/"ORIGINAL_SERVICE_PERMIT.json"
    while not permit.exists():
        C.need(time.monotonic()-started<15,"original service handshake deadline")
        time.sleep(.02)
    authorization=C.strict(C.read(permit))
    C.need(authorization["main_pid"]==os.getpid() and authorization["manifest_sha256"]==msha and
           authorization["observed_running"] is True,"held original service permit")
    frozen=C.strict(C.read(root/"FROZEN_ENVIRONMENT.private.json",4*C.MiB))
    C.need(all(os.environ.get(k)==v for k,v in frozen["environment"].items()),"exact worker environment")
    C.save(root/"ENVIRONMENT_BEFORE.json",prepare.audit_environment(frozen))
    sinv=C.strict(C.read(root/"SOURCE_FINAL_INVENTORY.json",16*C.MiB))
    cinv=C.strict(C.read(root/"COMPILER_INVENTORY.json",16*C.MiB))
    overlays=C.strict(C.read(root/"HARNESS_OVERLAYS.json"))
    C.save(root/"SOURCE_BEFORE.json",Q.recheck_inventory(source,sinv,overlays))
    C.save(root/"COMPILER_BEFORE.json",Q.recheck_inventory(compiler,cinv))
    input_snapshot=C.strict(C.read(root/"PREPARED_INPUT_SNAPSHOT.json",8*C.MiB))
    C.need(Q.product_inventory(root/"prepared")==input_snapshot,"complete prepared original inputs")
    C.save(root/"PREPARED_INPUTS_BEFORE.json",input_snapshot,8*C.MiB)
    import held_commands as H
    H.START=started;H.DEADLINE=started+7185
    phases=[]
    def phase(label,argv,seconds,cpu=(1800,1900),address_space=None,file_cap=256*C.MiB,cwd=None):
        Q.verify_tools(frozen["tools"])
        request={"schema":"fee-act.production.phase-request.r0","argv":[str(x) for x in argv],
            "CPU_soft_hard":list(cpu),"AS_bytes":address_space,"file_bytes":file_cap,
            "wall_seconds":seconds,"retry":0}
        path=root/"stages"/(label+".phase.json");C.save(path,request)
        before=resource.getrusage(resource.RUSAGE_CHILDREN)
        code=H.run(label,[frozen["tools"]["python3"]["path"],"-I","-S","-B",
                         str(capsule/"controls/stage_entry.py"),str(path)],seconds+2,
                         cwd=source/"codex-rs" if cwd is None else cwd)
        after=resource.getrusage(resource.RUSAGE_CHILDREN)
        item={"label":label,"returncode":code,"reaped_children_user_cpu_delta":after.ru_utime-before.ru_utime,
              "reaped_children_system_cpu_delta":after.ru_stime-before.ru_stime,
              "per_process_limits":request,"maximum_children_rss_kib":after.ru_maxrss}
        phases.append(item);C.save(root/"stages"/(label+".resource.json"),item)
        C.need(code==0,"original phase failed, no retry: "+label)
        return root/"stages"/(label+".stdout")
    # rustup proxies require the selected argv[0] basename. Bytes are pinned
    # through the resolved file, but execution preserves the original symlink.
    T={k:v["selected_path"] for k,v in frozen["tools"].items()}
    try:
        # Complete official production pipeline; none of its bootstrap/native
        # compiler executions are counted as ACT application calls.
        state["formal_build_invocations"]+=1
        phase("formal_B3",[T["python3"],"-B",source/"hia/build.py","--hepta-root",compiler,
              "--output",native],1200,cpu=(1800,1900),cwd=source)
        report=C.strict(C.read(native/"build.json",32*C.MiB))
        lock_raw=C.read(source/"hia/toolchain.json",2*C.MiB);lock=C.strict(lock_raw)
        C.need(report["status"]=="built" and report["build_mode"]=="native-selfhost" and
            report["compiler_fixed_point"] is True and report["compiler_sha256"]==Q.BOOTSTRAP and
            len(report["bootstrap_generations"])==3 and all(x["produced_sha256"]==Q.BOOTSTRAP
            for x in report["bootstrap_generations"]),"actual B1=B2=B3 full fixed point")
        C.need(report["toolchain"]==lock and report["toolchain_lock_sha256"]==C.pin(lock_raw)["sha256"] and
            len(lock["modules"])==194 and set(report["modules"])==set(lock["modules"]) and
            set(report["platform_components"])=={"fd_transfer","fd_sync"},"194 plus2 original production closure")
        C.need(report["fee_aware_act_allocator_profile"]=="libc-calloc-free-v1" and
            report["gaussian_pairwise_allocator_profile"]=="libc-calloc-free-v1","separate explicit allocator profiles")
        archives={}
        for name in ("fee_aware_act","gaussian_pairwise_forecast"):
            r=report["modules"][name];a=r["codex_link_abi"]
            C.need(r["allocator_profile"]=="libc-calloc-free-v1" and
                r["source_sha256"]==Q.stream_pin(source/("hia/"+name+".hepta"),C.MiB)["sha256"] and
                a["symbol"]=="codex_hia_"+name and a["archive"]=="libcodex_hia_"+name+".a" and
                a["archive_member"]=="hia.o" and a["defined_symbols"]==["codex_hia_"+name] and
                sorted(a["undefined_symbols"])==["calloc","free"],"exact production static archive profile")
            p=Q.stream_pin(native/a["archive"],16*C.MiB)
            C.need(p=={"bytes":a["archive_bytes"],"sha256":a["archive_sha256"]},"actual admitted archive")
            archives[name]=p
        C.save(root/"FORMAL_BINDING.json",{"modules":194,"platform_components":2,"report":C.pin(C.read(native/"build.json",32*C.MiB)),
            "archive_pins":archives,"bootstrap_sha256":Q.BOOTSTRAP,"production_extent":1048576})
        # All formal completed products are saved before any application call.
        products=Q.seal_tree(native,root/"products"/"COMPLETE_FORMAL_NATIVE.zip",256*C.MiB)
        C.save(root/"products"/"FORMAL_CUSTODY.json",products)
        formal_snapshot=Q.product_inventory(native)
        C.save(root/"NATIVE_PRODUCTS_BEFORE.json",formal_snapshot,8*C.MiB)
        features="codex-hepta-neuron/fee-aware-act-native,codex-hepta-neuron/gaussian-pairwise-forecast-native"
        scoped=["-p","codex-hepta-neuron","-p","codex-utils-hia-native","--locked","--offline","--features",features]
        phase("scoped_fix",[T["just"],"fix",*scoped],2400)
        phase("format",[T["just"],"fmt"],600)
        # Formatting and fix are genuine required commands. Any changed byte
        # stops this frozen attempt before the application panel, not a rebind.
        Q.recheck_inventory(source,sinv,overlays)
        phase("format_check",[T["just"],"fmt","--check"],600)
        phase("bazel_lock_update",[T["just"],"bazel-lock-update"],900,cwd=source)
        Q.recheck_inventory(source,sinv,overlays)
        phase("bazel_lock_check",[T["just"],"bazel-lock-check"],300,cwd=source)
        phase("scoped_clippy",[T["just"],"clippy",*scoped],2400)
        registration_results=[]
        for pattern,label,count in (("test_gaussian_forecast_registration.py","gaussian_registration",4),
                                    ("test_fee_aware_act_registration.py","ACT_registration",5)):
            phase(label,[T["python3"],"-B","-m","unittest","discover","-v","-s","hia/tests","-p",pattern],
                  60,cpu=(30,35),address_space=512*C.MiB,file_cap=16*C.MiB,cwd=source)
            actual=C.read(root/"stages"/(label+".stderr"),16*C.MiB).decode("utf-8")
            lines=actual.splitlines()
            passed=[line for line in lines if re.fullmatch(r"test_[A-Za-z0-9_]+ \(.+\) \.\.\. ok",line)]
            C.need(len(passed)==len(set(passed))==count and
                   re.search(r"(?m)^Ran "+str(count)+r" tests in [0-9.]+s$",actual) is not None and
                   lines[-1:]==["OK"],"complete actual registration count, no skip")
            registration_results.append({"label":label,"passed":count,"identities":passed})
        C.save(root/"REGISTRATION_RESULTS.json",registration_results)
        expression=" | ".join("test(="+name+")" for name in protocol["pure_test_names"])
        phase("metadata",[T["cargo"],"metadata","--format-version","1","--locked","--offline",
              "--filter-platform","x86_64-unknown-linux-gnu"],300)
        listing_path=phase("list_pure",[T["cargo"],"nextest","list","--message-format","json",
              "--cargo-metadata",root/"stages/metadata.stdout","-p","codex-hepta-neuron","--locked","--offline",
              "--features",features,"--lib","-E",expression],1200)
        listing=C.strict(C.read(listing_path,32*C.MiB));selected=[];ignored=[];excluded=[]
        C.need(set(listing["rust-suites"])=={"codex-hepta-neuron"},"one exact selected library suite")
        suite=listing["rust-suites"]["codex-hepta-neuron"]
        C.need(suite["kind"]=="lib" and suite["status"]=="listed","real compiled listing")
        test_binary=Path(suite["binary-path"]).resolve(strict=True)
        C.need(test_binary.is_relative_to(Path(os.environ["CARGO_TARGET_DIR"])),"original test binary in own target")
        for name,row in suite["testcases"].items():
            C.need(type(row["ignored"]) is bool and row["filter-match"]["status"] in ("matches","mismatch"),"full listing fields")
            (ignored if row["ignored"] else selected if row["filter-match"]["status"]=="matches" else excluded).append(name)
        C.need(sorted(selected)==sorted(protocol["pure_test_names"]) and len(selected)==5 and
            listing["test-count"]==len(selected)+len(ignored)+len(excluded),"all5 pure tests, full excluded inventory")
        test_pin=Q.stream_pin(test_binary,2*C.GiB)
        C.save(root/"PURE_LISTING.json",{"selected":selected,"ignored":ignored,"excluded":excluded,
            "binary":test_pin,"test_binary_full_bytes_included":False,"not_test_execution":True})
        phase("pure_tests",[T["just"],"test","-p","codex-hepta-neuron","--locked","--offline",
              "--features",features,"--lib","--retries","0","--test-threads","2","--success-output","immediate","-E",expression],
              180,cpu=(120,125),address_space=2*C.GiB)
        C.need(Q.stream_pin(test_binary,2*C.GiB)==test_pin,"same actual listed test executable after all five tests")
        junit=source/"codex-rs/target/nextest/local/junit.xml"
        xml=C.read(junit,16*C.MiB);C.write_new(root/"PURE_TESTS.junit.xml",xml,16*C.MiB)
        tree=ET.fromstring(xml);cases=list(tree.iter("testcase"))
        C.need(len(cases)==5 and len({(x.attrib["classname"],x.attrib["name"]) for x in cases})==5 and
            {(x.attrib["classname"],x.attrib["name"]) for x in cases}=={("codex-hepta-neuron",x) for x in selected} and
            not any(x.tag in {"failure","error","skipped","rerunFailure","rerunError","flakyFailure","flakyError"}
                    for c in cases for x in c.iter()),"all5 exact selected tests with no skip or retry")
        C.need(tree.attrib.get("tests")=="5" and all(tree.attrib.get(k)=="0" for k in ("errors","failures","skipped")),
               "original JUnit aggregate fields")
        logs=(C.read(root/"stages/pure_tests.stdout",32*C.MiB)+b"\n"+
              C.read(root/"stages/pure_tests.stderr",32*C.MiB)).decode(errors="replace")
        logs=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]","",logs)
        passes=[line for line in logs.splitlines() if re.search(r"^\s*PASS\s+\[",line)]
        summaries=[line for line in logs.splitlines() if "Summary" in line and re.search(r"\btests? run:",line)]
        C.need(len(passes)==5 and any(H.summary_matches(line,5,len(ignored)+len(excluded)) for line in summaries),
               "all five actual PASS logs and complete selected/excluded summary")
        C.save(root/"PURE_TESTS_ACCEPTANCE.json",{"passed":5,"test_identities":selected,"summary_lines":summaries,
               "PASS_lines":len(passes),"excluded_count":len(excluded),"ignored_count":len(ignored),"retries":0})
        overlays["codex-rs/target/nextest/local/junit.xml"]=C.pin(xml)
        C.save(root/"SOURCE_RUNTIME_OUTPUTS.json",{"codex-rs/target/nextest/local/junit.xml":C.pin(xml)})
        raw_stdout=phase("build_raw_caller",[T["cargo"],"build","--locked","--offline","-p","codex-utils-hia-native",
              "--example","fee_act_raw_r0","--features","fee-aware-act","--message-format","json"],1200)
        typed_stdout=phase("build_typed_caller",[T["cargo"],"build","--locked","--offline","-p","codex-hepta-neuron",
              "--example","fee_act_typed_r0","--features","fee-aware-act-native,gaussian-pairwise-forecast-native",
              "--message-format","json"],1200)
        def executable(log,name):
            rows=[C.strict(x) for x in C.read(log,32*C.MiB).splitlines() if x.startswith(b"{")]
            found=[r for r in rows if r.get("reason")=="compiler-artifact" and r.get("target",{}).get("name")==name
                   and "example" in r["target"]["kind"] and r.get("executable")]
            C.need(len(found)==1,"one original exact example executable")
            p=Path(found[0]["executable"]).resolve(strict=True)
            C.need(p.is_relative_to(Path(os.environ["CARGO_TARGET_DIR"])),"original isolated executable")
            target=root/"products"/(name+".original")
            C.write_new(target,C.read(p,128*C.MiB),128*C.MiB)
            return p,Q.stream_pin(p,128*C.MiB)
        raw_binary,raw_pin=executable(raw_stdout,"fee_act_raw_r0")
        typed_binary,typed_pin=executable(typed_stdout,"fee_act_typed_r0")
        C.save(root/"CALLER_BINDINGS.json",{"raw":raw_pin,"typed":typed_pin,"formal_archives":archives,
            "full_binaries_saved":True,"borrowed_extent":1048576})
        Q.recheck_inventory(source,sinv,overlays);Q.recheck_inventory(compiler,cinv)
        C.need(Q.product_inventory(native)==formal_snapshot,"complete B3 products unchanged before actual application")
        C.need(Q.product_inventory(root/"prepared")==input_snapshot,"prepared inputs unchanged before application")
        state["raw_caller_started"]=True
        phase("raw_8633",[raw_binary,root/"prepared/RAW_PANEL.bin",root/"raw"],200,
              cpu=(180,180),address_space=512*C.MiB,file_cap=16*C.MiB)
        C.need(Q.stream_pin(raw_binary,128*C.MiB)==raw_pin,"same raw executable after execution")
        state["typed_caller_started"]=True
        phase("typed_43",[typed_binary,root/"prepared",root/"typed"],90,
              cpu=(60,65),address_space=C.GiB,file_cap=16*C.MiB)
        C.need(Q.stream_pin(typed_binary,128*C.MiB)==typed_pin,"same typed executable after execution")
        phase("saved_reader",[T["python3"],"-I","-S","-B",capsule/"controls/entry.py","read_saved",
              capsule,msha,root],90,cpu=(60,65),address_space=C.GiB,file_cap=32*C.MiB,cwd=source)
        final_input=Q.product_inventory(root/"prepared")
        C.need(final_input==input_snapshot,"all prepared input bytes unchanged after actual calls")
        C.save(root/"PREPARED_INPUTS_AFTER.json",final_input,8*C.MiB)
        final_native=Q.product_inventory(native)
        C.need(final_native==formal_snapshot,"complete B3 product bytes unchanged after all actual calls")
        C.save(root/"NATIVE_PRODUCTS_AFTER.json",final_native,8*C.MiB)
        C.save(root/"ENVIRONMENT_AFTER.json",prepare.audit_environment(frozen))
        C.save(root/"SOURCE_AFTER.json",Q.recheck_inventory(source,sinv,overlays))
        C.save(root/"COMPILER_AFTER.json",Q.recheck_inventory(compiler,cinv))
        state.update(status="passed",phases=phases,raw_application_calls=8633,typed_ACT_calls=40,
            typed_forecast_calls=3,total_application_calls=8676,pure_tests=5,registration_tests=9,reference_oracle_calls=0,
            no_application_warmup_or_retry=True,elapsed_seconds=time.monotonic()-started,
            formal_native_compiler_execution_count="separately in unmodified full B3 build report")
        C.need(state["elapsed_seconds"]<7185,"whole worker final wall")
        C.save(root/"WORKER_RESULT.json",state,4*C.MiB)
        for path in (root/"stages",root/"products",root):C.fsync_dir(path)
        C.need(time.monotonic()-started<7185,"post-fsync worker final wall")
    except BaseException as error:
        state.update(status="failed",error={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()},
                     phases=phases,elapsed_seconds=time.monotonic()-started)
        C.save(root/"FAILURE.json",state,8*C.MiB)
        raise
