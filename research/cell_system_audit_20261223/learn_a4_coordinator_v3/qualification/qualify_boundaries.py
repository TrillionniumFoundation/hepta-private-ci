"""Original 20 artificial boundary cases; no model/native/optimizer execution."""
import argparse,pathlib,sys,time,traceback
SOURCE_SHA="460ca447d95612183d20856a9cc3cdbf535243f692a26c6ceb354ac149b6925d"
QUAL_SHA="660c74f40c422d3d75dcbe6a9eab03925880da22fdcbb72e919e3e3f8a58f6ad"
BINARY_SHA="f447a5078ee05e42913efdf10d8a500a5528b035a84e3c5ab8953106eb34bf3e"
LIMIT_NS=180_000_000_000

def main():
    if sys.flags.optimize or not sys.dont_write_bytecode or not sys.flags.isolated:
        raise RuntimeError("original -I -B unoptimized Python required")
    parser=argparse.ArgumentParser()
    for name in ("inputs","inputs-sha256","go","go-sha256","output"):
        parser.add_argument("--"+name,required=True)
    args=parser.parse_args()
    root_source=pathlib.Path(__file__).resolve().parent.parent
    sys.path.insert(0,str(root_source/"source"))
    from bindings import require,pin,pinned,decode,put_json,checked_path
    from science_gate import admit_sources
    began=time.monotonic_ns()
    cp,gp=pin(args.inputs,65536),pin(args.go,65536)
    require(cp["sha256"]==args.inputs_sha256 and gp["sha256"]==args.go_sha256,"original inputs/GO")
    cfg,go=decode(pinned(cp,65536)),decode(pinned(gp,65536))
    require(cfg["schema"]=="hepta.learn.har.a4-boundary-execution-inputs.v3"
        and go["schema"]=="hepta.learn.har.a4-boundary-execution-go.v3"
        and go["status"]=="GO" and go["stage"]=="20_artificial_boundary_cases"
        and go["execution_inputs_sha256"]==cp["sha256"]
        and go["source_manifest_sha256"]==cfg["source_manifest"]["sha256"]
        and go["planned_case_count"]==20 and go["reader_calls"]==go["native_calls"]==0
        and go["optimizer_calls"]==go["official_data_reads"]==0
        and go["active_limit_ns"]==LIMIT_NS and go["automatic_retries"]==0,"separate finite boundary GO")
    before=admit_sources(root_source,cfg["source_manifest"])
    require(cfg["a2_source_manifest"]["sha256"]==SOURCE_SHA
        and cfg["a2_qualification"]["sha256"]==QUAL_SHA,"actual original A2 V9")
    pinned(cfg["a2_source_manifest"],65536)
    old=decode(pinned(cfg["a2_qualification"],1048576))
    require(old["status"]=="PASS" and old["source_manifest_sha256"]==SOURCE_SHA
        and old["binary_sha256"]==BINARY_SHA
        and old["original_result"]["confirmed_reader_calls_from_original_checked_artifacts"]==133
        and old["original_result"]["phase_checks_completed"]==30
        and old["original_terminal_deadline_gate"]["status"]=="PASS","prior A2 facts, no recount")
    output=checked_path(args.output)
    require(not output.exists() and output.parent.is_dir(),"new qualification output")
    output.mkdir()
    put_json(output/"WRAPPER_BEGIN.json",{"inputs":cp,"go":gp,
        "original_begin_ns":began,"original_deadline_ns":began+LIMIT_NS,
        "prior_A2":cfg["a2_qualification"],"new_model_or_native_calls":0},65536)
    result=None
    try:
        sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
        from reference_loader import load_references
        refs=load_references(root_source/"references")
        from qualification_boundaries import run_boundary_qualification
        result=run_boundary_qualification(output/"cases",refs)
        value=decode(pinned(result,4*1048576))
        require(value["status"]=="PASS" and value["case_count"]==value["passed"]==20,
                "complete original 20-case roster")
        require(admit_sources(root_source,cfg["source_manifest"])==before,"full source closure unchanged")
        require(time.monotonic_ns()<began+LIMIT_NS,"original deadline through all checks")
        put_json(output/"WRAPPER_RESULT.json",{
            "schema":"hepta.learn.har.a4-boundary-wrapper-result.v3","status":"PASS",
            "case_result":result,"planned":20,"completed":20,"new_model_or_native_calls":0,
            "official_data_reads":0,"prior_actual_A2":cfg["a2_qualification"],
            "full_study_or_optimizer_execution_qualified":False,
            "source_manifest":cfg["source_manifest"],"elapsed_ns":time.monotonic_ns()-began},65536)
        require(time.monotonic_ns()<began+LIMIT_NS,"deadline includes result retention")
    except BaseException:
        put_json(output/"WRAPPER_FAILURE.json",{
            "schema":"hepta.learn.har.a4-boundary-wrapper-failure.v3","status":"FAILED",
            "original_case_result":result,"error":traceback.format_exc(),
            "elapsed_ns":time.monotonic_ns()-began,"automatic_retry":0,
            "new_model_or_native_calls":0,"official_data_reads":0},1048576)
        raise
    return 0

if __name__=="__main__":
    raise SystemExit(main())
