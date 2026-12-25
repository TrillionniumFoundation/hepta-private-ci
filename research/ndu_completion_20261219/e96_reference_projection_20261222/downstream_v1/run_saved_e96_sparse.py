"""Thin fixed-data algebra call; no subprocess, model, candidate, or network work."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time
import traceback
import types

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/downstream_review_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-e96-sparse-reference-result-282018167c22-v1")
HELPER = SOURCE.parent/"qualification_owner_review_v2/e96_qual_owner_io.py"
HELPER_SIZE,HELPER_SHA = 5778,"656e704aa666710d5d0bca32b2fe8a92719f738d423d798911d85a451193a5e3"
SEEDS,HEIGHTS = (7103,8207,9301),(110,112,104,3667)


def load(name,path,raw):
    if name in sys.modules:
        raise ValueError("first_fixed_module:"+name)
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw,str(path),"exec"),vars(module))
    return module


def main():
    started,cpu = time.monotonic(),time.process_time_ns()
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256",required=True)
    args = parser.parse_args()
    result = dict(schema="hepta.e96.saved-sparse-stage.v1",passed=False,failure=None,
        cleanup_failures=[],seeds={str(s):dict(status="not_run") for s in SEEDS},
        constructor_attempts=0,checker_attempts=0,new_model_calls=0,new_reverse_calls=0,
        new_parameter_edits=0,new_endpoint_trials=0,Gamma_determined=False,
        unreported_interrupted_API_work_is_unknown=True)
    io,book,manifest,plan,old_digits = None,None,None,None,None
    made = False
    written,bytes_written,per_seed = {},0,{str(s):0 for s in SEEDS}
    def guard(reserve=0):
        if time.monotonic()-started+reserve >= 85:
            raise TimeoutError("fixed_sparse_stage_deadline")
    def fail(error):
        item = dict(type=type(error).__name__,message=str(error),
            traceback="".join(traceback.format_exception(type(error),error,error.__traceback__)))
        if result["failure"] is None:
            result["failure"] = item
        else:
            result["cleanup_failures"].append(item)
        result["passed"] = False
    def dump(name,value):
        nonlocal bytes_written
        guard()
        raw = (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
        io.need(name not in written and len(raw) <= 4 << 20
            and bytes_written+len(raw) <= 16 << 20,"finite_sparse_output_bytes")
        head = name.split("/")[0]
        if head in per_seed:
            io.need(per_seed[head]+len(raw) <= 4 << 20,"one_seed_input_and_result_4MiB")
            per_seed[head] += len(raw)
        bytes_written += len(raw)
        written[name] = dict(reserved_bytes=len(raw),complete=False)
        pin = io.save(OUTPUT/name,value)
        io.need(pin["bytes"] == len(raw),"same_canonical_write")
        written[name] = dict(complete=True,**pin)
        guard()
        return pin
    def sources():
        observed,raw = {},{}
        entries = dict(manifest["files"])
        entries["SOURCE_MANIFEST.json"] = result["source_manifest"]
        current = io.inventory(SOURCE,guard,1 << 20,32)
        io.need(set(current["files"]) == set(entries),"exact_source_file_set")
        for name,pin in sorted(entries.items()):
            io.need("/" not in name and name not in (".",".."),"flat_source_names")
            raw[name],observed[name] = book.read(SOURCE/name,pin,body=True)
        for name,pin in sorted(plan["dependencies"].items()):
            raw[name],observed[name] = book.read(Path(pin["path"]),pin,body=True)
        return observed,raw
    try:
        guard()
        if not (__debug__ and sys.flags.isolated == sys.flags.no_site == 1
                and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0
                and Path(__file__).resolve(strict=True).parent == SOURCE):
            raise ValueError("fixed_isolated_entry")
        if OUTPUT.exists() or OUTPUT.is_symlink() or OUTPUT.parent.resolve(strict=True) != OUTPUT.parent:
            raise ValueError("exclusive_new_algebra_output")
        OUTPUT.mkdir(exist_ok=False)
        made = True
        for seed in SEEDS:
            (OUTPUT/str(seed)).mkdir(exist_ok=False)
        with HELPER.open("rb") as stream:
            raw = stream.read(HELPER_SIZE+1)
        if len(raw) != HELPER_SIZE or hashlib.sha256(raw).hexdigest() != HELPER_SHA:
            raise ValueError("fixed_byte_helper_before_import")
        io = load("e96_qual_owner_io",HELPER,raw)
        book = io.Book(guard)
        book.byte_cap,book.call_cap = 32 << 20,128
        manifest,pin = book.json(SOURCE/"SOURCE_MANIFEST.json",limit=65536)
        io.need(pin["sha256"] == args.manifest_sha256,"published_source_manifest")
        result["source_manifest"] = pin
        plan,_ = book.json(SOURCE/"INPUT_PLAN.json",manifest["files"]["INPUT_PLAN.json"])
        before,raw_sources = sources()
        result["source_before"] = before
        original = {}
        result["input_before"] = {}
        for key,pin in sorted(plan["data"].items()):
            original[key],result["input_before"][key] = book.read(Path(pin["path"]),pin,body=True)
        saved_manifest,index = (io.strict(original[k]) for k in ("E96_manifest","strict_index"))
        for key,pin in plan["data"].items():
            if "manifest_member" in pin:
                io.need(saved_manifest["files"][pin["manifest_member"]] ==
                    {k:pin[k] for k in ("bytes","sha256")},"same_E96_manifest_member")
            if "strict_index_member" in pin:
                io.need(index["files"][pin["strict_index_member"]] ==
                    {k:pin[k] for k in ("bytes","sha256")},"same_strict_index_member")
        io.need(len(plan["data"]) == 13 and sum(p["bytes"] for p in plan["data"].values())
            == 4176043,"fixed_thirteen_saved_inputs")
        owner,science = (io.strict(original[k]) for k in ("E96_owner","E96_result"))
        io.need(owner["passed"] is True and science["passed"] is True
            and owner["source_before"] == owner["source_after"]
            and owner["runtime_before"] == owner["runtime_after"]
            and owner["source_manifest"] == plan["E96_owner_source_manifest"]
            and science["failure"] is None and science["finalization_failure"] is None
            and saved_manifest["owner_passed_before_final_scan"] is True,
            "same_complete_saved_E96_stage")
        io.need("torch" not in sys.modules and "numpy" not in sys.modules,"algebra_only_imports")
        old_digits = sys.get_int_max_str_digits()
        sys.set_int_max_str_digits(10000)
        result["integer_decimal_limit"] = dict(original=old_digits,stage=10000)
        budget = load("rational_budget",SOURCE/"e96_sparse_budget.py",raw_sources["e96_sparse_budget.py"])
        mapper = load("e96_sparse_fields",SOURCE/"e96_sparse_fields.py",raw_sources["e96_sparse_fields.py"])
        solve = load("sparse_nullspace",Path(plan["dependencies"]["solver"]["path"]),raw_sources["solver"])
        check = load("check_saved",Path(plan["dependencies"]["checker"]["path"]),raw_sources["checker"])
        io.need(budget.CAPS == plan["per_API_caps"],"explicit_new_return_and_proof_bit_profile")
        result["upstream_actual_H"] = plan["upstream_actual_H"]
        result["upstream_H_was_verified_by_Root_not_queried_here"] = True
        for seed in SEEDS:
            guard(22)
            key = str(seed)
            detail = dict(status="mapping",complete=False,constructor_started=False,checker_started=False)
            result["seeds"][key] = detail
            projection,cost,strict = (io.strict(original[key+"/"+name])
                                     for name in ("projection","cost","strict"))
            observation = {}
            detail["mapping_observation"] = observation
            document = mapper.extract(projection,cost,strict,observation)
            heights = []
            for row,bound in zip([document["b0"],*document["B"]],HEIGHTS,strict=True):
                maximum = max(max(abs(n).bit_length(),d.bit_length()) for n,d in row)
                io.need(maximum <= bound,"fixed_actual_row_height_bound")
                heights.append(maximum)
            detail["row_heights"] = heights
            detail["height_records_checked"] = 128
            detail["mapping_file"] = dump(key+"/MAPPING.json",observation)
            detail["input_file"] = dump(key+"/INPUT.json",document)
            guard(12)
            detail["constructor_started"] = True
            detail["status"] = "constructor_started"
            result["constructor_attempts"] += 1
            constructed = solve.solve(document)
            detail["constructor_cost"] = constructed["cost"]
            detail["constructor_file"] = dump(key+"/CONSTRUCTOR.json",constructed)
            io.need(constructed["complete"] is True and constructed["failure"] is None
                and constructed["status"] in ("positive","inconclusive")
                and constructed["cost"]["caps"] == budget.CAPS,"complete_actual_constructor")
            guard(12)
            detail["checker_started"] = True
            detail["status"] = "checker_started"
            result["checker_attempts"] += 1
            checked = check.check(document,constructed)
            detail["checker_cost"] = checked["cost"]
            detail["checker_file"] = dump(key+"/CHECK.json",checked)
            io.need(checked["complete"] is True and checked["passed"] is True
                and checked["failure"] is None and checked["status"] == constructed["status"]
                and checked["cost"]["caps"] == budget.CAPS,"complete_independent_saved_checker")
            detail.update(status=checked["status"],complete=True,
                sparse_positive_witness=checked["status"] == "positive",
                Gamma_determined=False,formed_candidates=0)
            guard()
        result["passed"] = True
    except BaseException as error:
        fail(error)
    finally:
        if book is not None and manifest is not None and plan is not None:
            if "source_before" in result:
                try:
                    after,_ = sources()
                    result["source_after"] = after
                    io.need(after == result["source_before"],"all_sources_unchanged")
                except BaseException as error:
                    fail(error)
            if "input_before" in result:
                result["input_after"] = {}
                try:
                    for key,pin in sorted(plan["data"].items()):
                        result["input_after"][key] = book.read(Path(pin["path"]),pin)
                    io.need(result["input_before"] == result["input_after"]
                        and len(result["input_after"]) == 13,"all_original_data_unchanged")
                except BaseException as error:
                    fail(error)
            try:
                io.need("torch" not in sys.modules and "numpy" not in sys.modules,"no_model_runtime_imports")
                guard()
            except BaseException as error:
                fail(error)
        if old_digits is not None:
            try:
                sys.set_int_max_str_digits(old_digits)
                result["integer_decimal_limit"]["restored"] = sys.get_int_max_str_digits() == old_digits
                if not result["integer_decimal_limit"]["restored"]:
                    raise RuntimeError("integer_string_limit_restore")
            except BaseException as error:
                fail(error)
    final_inventory,manifest_pin,tail = None,None,None
    try:
        if not made or io is None or book is None:
            raise RuntimeError("saved_sparse_setup_incomplete")
        guard()
        current = io.inventory(OUTPUT,guard,16 << 20,16)
        io.need(set(current["files"]) == set(written),"all_reserved_sparse_outputs_present")
        if result["passed"]:
            io.need(result["constructor_attempts"] == result["checker_attempts"] == 3
                and current["file_count"] == 12
                and all(v["complete"] for v in written.values())
                and all(v["complete"] for v in result["seeds"].values()),"complete_three_seed_stage")
        result.update(output=str(OUTPUT),final_deadline_seconds=85,
            IO_before_RESULT=book.report(),bootstrap_read_bytes=HELPER_SIZE,
            output_before_RESULT=current,
            writer_before_RESULT=dict(reserved_bytes=bytes_written,per_seed_reserved_bytes=dict(per_seed),
                files={name:dict(value) for name,value in written.items()}),
            wall_before_RESULT_ns=int((time.monotonic()-started)*1e9),
            CPU_before_RESULT_ns=time.process_time_ns()-cpu,
            imported_runtime=dict(executable=sys.executable,version=sys.version,flags=str(sys.flags)),
            requires_actual_H0_complete_durable_confirmed_and_both_EOF=True,
            actual_outer_H_checked_here=False,
            scientific_scope="Fixed saved 512 training references only; no rho, Gamma optimum or endpoints.")
        cutoff = len(book.events)
        result_pin = dump("RESULT.json",result)
        members = {}
        for name,pin in sorted(written.items()):
            io.need(pin["complete"] is True,"complete_written_output_before_manifest")
            members[name] = book.read(OUTPUT/name,pin,4 << 20)
        manifest_pin = dump("MANIFEST.json",dict(schema="hepta.e96.saved-sparse-manifest.v1",
            files=members,passed_before_final_scan=result["passed"],
            requires_actual_successful_H_terminal=True))
        book.read(OUTPUT/"MANIFEST.json",manifest_pin,4 << 20)
        final_inventory = io.inventory(OUTPUT,guard,16 << 20,16)
        io.need(set(final_inventory["files"]) == set(members)|{"MANIFEST.json"},
            "all_final_sparse_files")
        if result["passed"]:
            io.need(final_inventory["file_count"] == 14,"complete_sparse_fourteen_files")
        guard()
        tail = dict(read_bytes=book.bytes,read_calls=len(book.events),
            events_after_RESULT=book.events[cutoff:],reserved_output_bytes=bytes_written,
            per_seed_reserved_bytes=dict(per_seed))
    except BaseException as error:
        fail(error)
    summary = dict(schema="hepta.e96.saved-sparse-terminal.v1",passed=result["passed"],
        failure=result["failure"],cleanup_failures=result["cleanup_failures"],
        output=str(OUTPUT),manifest=manifest_pin,final_inventory=final_inventory,
        final_IO=tail,seeds=result["seeds"],constructor_attempts=result["constructor_attempts"],
        checker_attempts=result["checker_attempts"],
        elapsed_before_stdout_ns=int((time.monotonic()-started)*1e9),
        actual_H_terminal_and_both_EOF_required=True)
    try:
        raw = json.dumps(summary,sort_keys=True,separators=(",",":"),allow_nan=False)
        if len(raw.encode()) > 65536:
            raise ValueError("finite_terminal_summary")
        print(raw,flush=True)
        guard()
    except BaseException as error:
        print(json.dumps(dict(passed=False,post_finalization_failure=dict(
            type=type(error).__name__,message=str(error))),sort_keys=True),flush=True)
        return 1
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
