#!/usr/bin/env python3
"""New real r4 Core/Java differential run and independent mapping mutations.
No r3 RESULT is recreated; every command, input and observation has new paths.
"""
import argparse, base64, hashlib, importlib.util, json, re, subprocess, sys, traceback
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def ref(path):
    path=Path(path);raw=path.read_bytes()
    return {"path":str(path),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
def program(name,params,result,body,effects="",blocks=None):
    return ("hia-asm.v2 hepta.hia.program.v8 "+name+"\nfn calculate("+params+") -> ("+result+
            ") effects("+effects+") entry(entry)\n"+
            ("block entry(*)\n"+body+"\n" if blocks is None else blocks)+"end\n").encode()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--r2-root",required=True,type=Path)
    parser.add_argument("--java",required=True,type=Path)
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args();out=args.output.absolute();out.mkdir(parents=True,exist_ok=False)
    report={"schema":"hepta.hia-r4-local-scalar-qualification.v1","passed":False,
            "identity":"new-r4-execution-not-reconstructed-r3","phone_calls":0,
            "android_execution":False,"native_elf_execution":False,
            "actual032_adapter_compiled":False,"actual_main_activity_callsite_patched":False,
            "product_consumer_executed":False,"commands":[],"cases":[],
            "runtime_refusals":[],"formal_refusals":[],"mapping_mutations":[],"request_cases":[]}
    def write_json(path,value):
        path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+"\n")
        return ref(path)
    def run(label,argv,wanted=0):
        result=subprocess.run([str(x) for x in argv],capture_output=True,timeout=45,cwd=ROOT)
        (out/(label+".stdout")).write_bytes(result.stdout);(out/(label+".stderr")).write_bytes(result.stderr)
        report["commands"].append({"label":label,"argv":[str(x) for x in argv],"exit_code":result.returncode,
             "stdout":ref(out/(label+".stdout")),"stderr":ref(out/(label+".stderr"))})
        if result.returncode!=wanted:
            raise RuntimeError(label+" unexpected exit "+str(result.returncode)+": "+result.stderr.decode(errors="replace")[-1500:])
        return result.stdout
    try:
        r2=args.r2_root.resolve()
        generator=load_module("prepare_app_scalar_r4",ROOT/"source/prepare_app_scalar_r4.py")
        audit=load_module("mapping_audit_r4_test",ROOT/"source/mapping_audit_r4.py")
        generator.original_inputs(r2)
        from hepta.hia_program import execute_program
        report["dependencies"]=[ref(r2/"SOURCE-MANIFEST.json"),ref(r2/"formal-d5d9b688/SOURCE-MANIFEST.json"),
                                ref(args.java),ref(args.java.parent.parent/"lib/modules")]
        report["source_inputs"]=[ref(x) for d in ["source","next-request-choice","tests"]
                                 for x in sorted((ROOT/d).glob("*")) if x.is_file()]
        programs={name:(r2/("fixtures-r2/"+name+".hia")).read_bytes() for name in "ABC"}
        vectors={"A":[[0],[1]],"B":[[0]],"C":[[0]]}
        for typ,width in [("u8",8),("u32",32),("u64",64)]:
            name="arithmetic_"+typ;maximum=(1<<width)-1
            programs[name]=program(name,"a:"+typ+",b:"+typ,typ,
                "  maximum:"+typ+" = const "+str(maximum)+"\n  sum:"+typ+" = int.add.wrap(a,b)\n"+
                "  difference:"+typ+" = int.sub.wrap(sum,maximum)\n"+
                "  product:"+typ+" = int.mul.wrap(difference,b)\n  ret(product)")
            vectors[name]=[[0,0],[maximum,1],[maximum,maximum],[1<<(width-1),2]]
        programs["zero_args"]=program("zero_args","","u64","  one:u64 = const 1\n  ret(one)")
        vectors["zero_args"]=[[]]
        programs["six_args"]=program("six_args",",".join("p"+str(i)+":u64" for i in range(6)),
                                     "u64","  ret(p5)")
        vectors["six_args"]=[[0,1,2,3,4,18446744073709551615]]
        chain=["  one:u8 = const 1"];prior="a"
        for i in range(63):
            name="v"+str(i);chain.append("  "+name+":u8 = int.add.wrap("+prior+",one)");prior=name
        chain.append("  ret("+prior+")")
        programs["max64_ops"]=program("max64_ops","a:u8","u8","\n".join(chain))
        vectors["max64_ops"]=[[255]]
        programs["ordered_subtraction"]=program("ordered_subtraction","z:u32,a:u32","u32",
                                                "  difference:u32 = int.sub.wrap(a,z)\n  ret(difference)")
        vectors["ordered_subtraction"]=[[7,100],[4294967295,1],[0,4294967295]]
        programs["return_early"]=program("return_early","input:u64","u64",
             "  zero:u64 = const 0\n  negative:u64 = int.sub.wrap(zero,input)\n"+
             "  unused:u64 = int.mul.wrap(input,input)\n  ret(negative)")
        vectors["return_early"]=[[1],[18446744073709551615]]
        programs["mixed_parameters"]=program("mixed_parameters","p0:u8,p1:u32,p2:u64,p3:u8,p4:u32,p5:u64","u64",
             "  byte_sum:u8 = int.add.wrap(p0,p3)\n  word_difference:u32 = int.sub.wrap(p4,p1)\n"+
             "  result:u64 = int.sub.wrap(p5,p2)\n  ret(result)")
        vectors["mixed_parameters"]=[[255,4294967295,5,1,7,8],[0,0,18446744073709551615,255,4294967295,0]]
        common=[ROOT/"source/HiaScalarInterpreter.java",ROOT/"source/HiaInitialBudgetPolicy.java",
                ROOT/"next-request-choice/HiaRequestIndexPolicy.java",ROOT/"tests/HiaScalarProbeR4.java"]
        prepared={};compiled={}
        for name,source in programs.items():
            case=out/name;case.mkdir();(case/"program.hia").write_bytes(source)
            binding=generator.build(source,r2,case/"prepared");prepared[name]=case/"prepared"
            assert binding["scalar_executed_during_generation"] is False and binding["budget_selected_during_generation"] is False
            assert binding["mapping_audit"]["passed"] is True
            classes=case/"classes";classes.mkdir();compiled[name]=classes
            run("compile-"+name,[args.java,"-m","jdk.compiler/com.sun.tools.javac.Main",
                "-encoding","UTF-8","-Xlint:all","-Werror","-d",classes,*common,case/"prepared/HiaCompiledScalar.java"])
            for index,arguments in enumerate(vectors[name]):
                core=(case/"prepared/core.json").read_bytes()
                expected=execute_program(core,binding["entry"],tuple(arguments),
                                          max_steps=128,max_heap_bytes=0,max_call_depth=1)
                original_ref=write_json(case/("original-core-"+str(index)+".json"),expected)
                ceiling="extended_10m_40r" if name in {"A","B","C"} else "-"
                actual=json.loads(run("execute-"+name+"-"+str(index),[args.java,"-cp",classes,
                     "org.trillionnium.hepta.local.HiaScalarProbeR4",case/"prepared/core.json",ceiling,"-",*map(str,arguments)]))
                assert actual["passed"] and int(actual["value"])==expected["values"][0]
                assert actual["steps"]==expected["steps"] and actual["core_sha256"]==expected["program_sha256"]
                assert actual["execution_kind"]=="java_scalar_interpreter"
                assert actual["product_consumer_executed"] is actual["native_execution"] is False and actual["phone_calls"]==0
                report["cases"].append({"program":name,"arguments":arguments,"formal_execution":original_ref,
                                        "actual_java":actual,"mapping_audit":ref(case/"prepared/MAPPING-AUDIT.json")})
            print(json.dumps({"phase":"program_complete","program":name,"cases":len(vectors[name]),"phone_calls":0}),flush=True)
        first=report["cases"][:4]
        assert [x["actual_java"]["value"] for x in first]==["0","1","1","0"]
        assert [x["actual_java"]["budget_id"] for x in first]==[
            "standard_5m_20r","extended_10m_40r","extended_10m_40r","standard_5m_20r"]
        def refused(name,which,arguments,ceiling="extended_10m_40r",core=None):
            value=json.loads(run("reject-"+name,[args.java,"-cp",compiled[which],
                "org.trillionnium.hepta.local.HiaScalarProbeR4",core or prepared[which]/"core.json",
                ceiling,"-",*arguments],65))
            assert value["passed"] is False
            value["decoded_error"]=base64.b64decode(value["error_utf8_base64"],validate=True).decode()
            report["runtime_refusals"].append({"name":name,"actual":value})
        refused("standard-ceiling","B",["0"],"standard_5m_20r")
        refused("return-two","A",["2"]);refused("negative","A",["-1"])
        refused("u8-overflow","arithmetic_u8",["256","0"],"-")
        refused("u32-overflow","A",["4294967296"]);refused("leading-zero","A",["00"])
        refused("not-number","A",["true"]);refused("wrong-arity","A",[])
        refused("unknown-ceiling","A",["0"],"untrusted_budget")
        refused("u64-overflow","six_args",["0","0","0","0","0","18446744073709551616"],"-")
        changed=out/"changed-core.json";changed.write_bytes((prepared["A"]/"core.json").read_bytes().replace(b"offset",b"offsEt",1))
        refused("changed-core","A",["0"],core=changed)
        for label,which,argument,count,wanted in [
             ("zero","A","0","2",0),("one","A","1","2",0),("different-program","B","0","2",0),
             ("singleton","A","1","1",65),("outside","A","2","2",65),
             ("empty","A","0","0",65),("too-many","A","0","17",65)]:
            value=json.loads(run("request-"+label,[args.java,"-cp",compiled[which],
               "org.trillionnium.hepta.local.HiaScalarProbeR4",prepared[which]/"core.json","-",count,argument],wanted))
            assert value["passed"]==(wanted==0) and value["product_consumer_executed"] is False
            report["request_cases"].append({"name":label,"expected_exit":wanted,"actual":value})
        selected=[x["actual"] for x in report["request_cases"][:3]]
        assert [x["request_index"] for x in selected]==[0,1,1]
        assert selected[0]["selected_request_fixture_base64"]!=selected[1]["selected_request_fixture_base64"]
        assert selected[1]["selected_request_fixture_base64"]==selected[2]["selected_request_fixture_base64"]
        negatives={
            "seven-params":program("seven",",".join("p"+str(i)+":u32" for i in range(7)),"u32","  ret(p6)"),
            "entry-mismatch":program("entry_mismatch","a:u32","u32","",blocks="block entry(b:u32)\n  ret(b)\n"),
            "duplicate-ssa":program("duplicate","a:u32","u32","  a:u32 = const 0\n  ret(a)"),
            "effectful-checked":program("checked","a:u32,b:u32","u32","  value:u32 = int.add.checked(a,b)\n  ret(value)","trap"),
            "signed-entry":program("signed","a:i64","i64","  ret(a)"),
            "two-blocks":program("two_blocks","a:u32","u32","",blocks="block entry(*)\n  jump other(a)\nblock other(value:u32)\n  ret(value)\n"),
            "missing-return":program("missing_return","a:u32","u32","  ret(unknown)") }
        more=chain[:-1]+["  extra:u8 = int.add.wrap("+prior+",one)","  ret(extra)"]
        negatives["sixty-five-ops"]=program("sixty_five","a:u8","u8","\n".join(more))
        refusals=out/"formal-refusals";refusals.mkdir()
        for name,source in negatives.items():
            (refusals/(name+".hia")).write_bytes(source);destination=refusals/(name+"-must-not-exist")
            try:
                generator.build(source,r2,destination)
            except Exception as error:
                assert type(error).__module__.startswith("hepta.") and type(error).__name__ in {
                    "HIAAssemblyRejected","HIAProgramRejected","AndroidArm64ScalarRejected"},repr(error)
                assert not destination.exists()
                entry={"name":name,"source":ref(refusals/(name+".hia")),
                       "error_class":type(error).__module__+"."+type(error).__name__,"error":str(error),
                       "no_generated_output":True}
                report["formal_refusals"].append(entry)
            else:
                raise AssertionError("formal negative accepted: "+name)
        # Independent checker must reject semantic table changes even when the
        # compiled class still names exactly the original valid Core SHA.
        def replace_int_array(raw,index,values):
            spans=list(re.finditer(rb"new int\[\]\{[^{}]*\}",raw));hit=spans[index]
            return raw[:hit.start()]+("new int[]{"+",".join(map(str,values))+"}").encode()+raw[hit.end():]
        sub=(prepared["ordered_subtraction"]/"HiaCompiledScalar.java").read_bytes()
        early=(prepared["return_early"]/"HiaCompiledScalar.java").read_bytes()
        mixed=(prepared["mixed_parameters"]/"HiaCompiledScalar.java").read_bytes()
        constant=(prepared["zero_args"]/"HiaCompiledScalar.java").read_bytes()
        widths=audit.decode_generated_java(mixed)["widths"];widths[0]=32
        wrong_return=early.replace(b', 1, 2, 64,\n',b', 1, 3, 64,\n')
        assert wrong_return!=early
        mutations=[
          ("opcode","ordered_subtraction",replace_int_array(sub,1,[1])),
          ("operand-order","ordered_subtraction",replace_int_array(replace_int_array(sub,2,[0]),3,[1])),
          ("constant","zero_args",constant.replace(b"0x0000000000000001L",b"0x0000000000000002L")),
          ("returned-ssa","return_early",wrong_return),
          ("unused-parameter-width","mixed_parameters",replace_int_array(mixed,0,widths)),
          ("extra-java-body","zero_args",constant+b"class UnexpectedBody {}\n")]
        directory=out/"mapping-mutations";directory.mkdir()
        for name,original,raw in mutations:
            core=(prepared[original]/"core.json").read_bytes()
            assert hashlib.sha256(core).hexdigest().encode() in raw
            path=directory/(name+".java");path.write_bytes(raw)
            try:
                audit.audit_mapping(core,raw)
            except audit.MappingRejected as error:
                report["mapping_mutations"].append({"name":name,"same_original_core_sha":True,
                    "mutated_java":ref(path),"error":str(error)})
            else:
                raise AssertionError("wrong lowering accepted: "+name)
        report.update(passed=True,positive_invocations=len(report["cases"]),program_count=len(programs),
            runtime_expected_refusals=len(report["runtime_refusals"]),
            formal_expected_refusals=len(report["formal_refusals"]),
            semantic_mapping_mutation_refusals=len(report["mapping_mutations"]),
            request_positive_invocations=3,request_expected_refusals=4,
            source_mapping_audited_for_every_program=True,generated_budget_id_constant=False,
            same_program_runtime_arguments_change_budget=True,
            product_task_dispatch=False,formal_dependency_reused_unchanged=True)
    except BaseException as error:
        report.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        path=out/"RESULT.json";write_json(path,report)
        print(json.dumps({"passed":report["passed"],"result":ref(path),
             "positive_invocations":report.get("positive_invocations"),
             "error":report.get("error"),"phone_calls":0}),flush=True)
    return 0 if report["passed"] else 1
if __name__=="__main__":
    sys.exit(main())
