"""Actual HIA frontend admission, limited source semantics, and integer oracle.

This task-owned subset evaluator is not the installed HIA VM. Missing VM/native
modules remain explicit blockers and never become successful execution claims.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import importlib
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
from prepare import K, Q, I64_MIN, I64_MAX, EXPORT, reference, valid_wire


def execute_subset(core, arguments):
    if not valid_wire(arguments):
        raise ValueError("wire decoder rejected arguments")
    fn=core["functions"][0]
    blocks={b["id"]:b for b in fn["blocks"]}
    block,incoming=blocks[fn["entry"]],arguments
    operations,arithmetic,maximum=0,0,0
    for _ in range(4):
        env={p["name"]:v for p,v in zip(block["params"],incoming)}
        for op in block["ops"]:
            operations+=1
            name,typ=op["out"][0]["name"],op["out"][0]["type"]
            v=[env[x] for x in op["args"]]
            code=op["op"]
            if code=="const": value=op["attrs"]["value"]
            elif code=="compare.le": value=v[0]<=v[1]
            elif code=="compare.ge": value=v[0]>=v[1]
            elif code=="compare.eq": value=v[0]==v[1]
            elif code=="bool.and": value=v[0] and v[1]
            elif code=="bit.and": value=v[0]&v[1]
            elif code in ("int.add.checked","int.sub.checked"):
                value=v[0]+v[1] if code=="int.add.checked" else v[0]-v[1]
                arithmetic+=1
                maximum=max(maximum,abs(value))
                if not I64_MIN<=value<=I64_MAX:
                    raise OverflowError("checked signed-64 overflow")
            else: raise ValueError("opcode outside declared evaluator subset")
            if typ=="bool" and type(value) is not bool:
                raise TypeError("boolean result")
            if typ in ("i64","u64") and type(value) is not int:
                raise TypeError("integer result")
            env[name]=value
        term=block["term"]
        if term["op"]=="ret":
            return env[term["values"][0]],dict(operations=operations,checked_arithmetic=arithmetic,
                                               max_abs_checked_intermediate=maximum)
        if term["op"]!="branch" or type(env[term["cond"]]) is not bool:
            raise ValueError("terminator outside declared subset")
        edge=term["then"] if env[term["cond"]] else term["else"]
        incoming=[env[x] for x in edge["args"]]
        block=blocks[edge["target"]]
    raise ArithmeticError("acyclic source bound exceeded")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--hia-package",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists(): raise FileExistsError("preserve previous observation")
    root=Path(__file__).resolve().parent
    frozen=root/"frozen"
    preparation=json.loads((frozen/"PREPARATION.json").read_text())
    for name,expected in preparation["files"].items():
        if digest(frozen/name)!=expected: raise ValueError("prepared artifact changed")
    started=perf_counter()
    sys.path.insert(0,str(args.hia_package.resolve(strict=True)))
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    from hepta.hia_program import verify_program,execute_program
    admitted=assemble_program((frozen/"kernel.hiaasm").read_text())
    core=admitted.as_dict()
    if core!=json.loads((frozen/"candidate_program.json").read_text()):
        raise AssertionError("assembly and Core differ")
    if assemble_program(render_assembly(admitted)).canonical_bytes!=admitted.canonical_bytes:
        raise AssertionError("actual frontend round trip differs")
    report=verify_program(admitted).report()
    abi=dict(export=core["exports"][0],parameters=[p["type"] for p in core["functions"][0]["params"]],
             returns=core["functions"][0]["returns"])
    if abi!=preparation["abi"]: raise AssertionError("source ABI differs")
    payload=gzip.decompress((frozen/"WORKLOAD.json.gz").read_bytes())
    if hashlib.sha256(payload).hexdigest()!=preparation["workload_uncompressed_sha256"]:
        raise ValueError("workload bytes changed")
    data=json.loads(payload)
    data["cases"].append(dict(category="maximum_sum_stress",
        arguments=[Q]+[Q,Q,0,Q,-Q,Q]*K,expected=0))
    observations,counts=[],Counter()
    maximum=0
    for index,case in enumerate(data["cases"]):
        expected=reference(case["arguments"])
        if expected!=case["expected"]: raise AssertionError("expected oracle differs")
        observed,trace=execute_subset(core,case["arguments"])
        if observed!=expected: raise AssertionError("source-model disagreement at "+str(index))
        if case["category"] in ("invalid_mass","invalid_coordinate_extreme","reversed_interval"):
            if trace["checked_arithmetic"]: raise AssertionError("invalid input reached arithmetic")
        maximum=max(maximum,trace["max_abs_checked_intermediate"])
        counts[(case["category"],str(observed))]+=1
        observations.append(dict(index=index,observed=observed,**trace))
    for case in data["codec_cases"]:
        if valid_wire(case) or reference(case)!=0: raise AssertionError("invalid wire accepted")
    runtime={}
    try:
        execute_program(admitted,EXPORT,data["cases"][0]["arguments"])
        runtime["installed_vm"]={"available":True,"full_workload_executed":False}
    except Exception as e:
        runtime["installed_vm"]={"available":False,"error_type":type(e).__name__,"message":str(e)}
    for name in ("hepta.hia_program_native","hepta.cli"):
        try:
            module=importlib.import_module(name)
            runtime[name]={"available":True,"path":module.__file__,"executed":False}
        except Exception as e:
            runtime[name]={"available":False,"error_type":type(e).__name__,"message":str(e)}
    package=args.hia_package.resolve()
    imported={}
    for name,module in sorted(sys.modules.items()):
        path=getattr(module,"__file__",None)
        if name.startswith("hepta") and path and Path(path).is_file():
            p=Path(path).resolve()
            imported[str(p.relative_to(package))]=digest(p)
    blob=json.dumps(observations,sort_keys=True,separators=(",",":")).encode()
    trace_path=args.out.with_name(args.out.stem+"_OBSERVATIONS.json.gz")
    trace_path.write_bytes(gzip.compress(blob,mtime=0))
    output=dict(schema="hepta.hcsn.paired-probability-q30.source-qualification.v1",
        status="source_checked_native_blocked",core_admitted=True,
        source_semantics_implementation="task-owned literal Core subset evaluator, not installed HIA VM",
        local_hia_frontend_report=report,source_abi=abi,typed_cases=len(observations),
        frozen_typed_cases=len(observations)-1,supplemental_cases=1,integer_mismatches=0,
        accepted=sum(row["observed"] for row in observations),
        rejected=sum(1-row["observed"] for row in observations),codec_rejections=len(data["codec_cases"]),
        max_abs_checked_intermediate=maximum,mathematical_checked_intermediate_bound=K*Q,
        categories=[dict(category=a,observed=int(b),count=c) for (a,b),c in sorted(counts.items())],
        native_code_executed=False,native_calls=0,machine_refinement_proved=False,
        production_adoption=False,training=False,qp_solver=False,runtime_status=runtime,
        frontend_imported_sources_sha256=imported,source_sha256=digest(frozen/"kernel.hiaasm"),
        core_sha256=admitted.sha256,preparation_sha256=digest(frozen/"PREPARATION.json"),
        checker_sha256=digest(Path(__file__)),oracle_sha256=digest(root/"prepare.py"),
        observations_sha256=digest(trace_path),
        environment=dict(python=sys.version,executable=sys.executable,platform=platform.platform()),
        wall_seconds=perf_counter()-started)
    args.out.write_text(json.dumps(output,indent=2,sort_keys=True)+"\n")
    print(json.dumps(output,sort_keys=True))


if __name__=="__main__":
    main()
