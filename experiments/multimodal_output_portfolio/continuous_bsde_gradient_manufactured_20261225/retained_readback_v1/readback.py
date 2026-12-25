"""Independent reader entry. No upstream scientific imports, new forward or new FD."""
import argparse,hashlib,json,os,pathlib,platform,resource,sys,time,traceback
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--expected-manifest",required=True)
    parser.add_argument("--reader-commit",required=True)
    parser.add_argument("--archive",required=True)
    parser.add_argument("--original-root",required=True)
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    source=pathlib.Path(__file__).resolve().parent
    for value in (args.archive,args.original_root,args.output):
        if not pathlib.Path(value).is_absolute():raise ValueError("absolute reader paths")
    out=pathlib.Path(args.output)
    if out.exists() or out==source or source in out.parents or pathlib.Path(args.original_root) in out.parents:
        raise ValueError("new reader output must be separate from immutable source/originals")
    raw=(source/"SOURCE_MANIFEST.json").read_bytes()
    if sha(raw)!=args.expected_manifest:raise ValueError("reader manifest mismatch")
    if len(args.reader_commit)!=40 or any(c not in "0123456789abcdef" for c in args.reader_commit):
        raise ValueError("full reader publication commit")
    manifest=json.loads(raw);members=manifest["members"]
    names={r["path"] for r in members}
    if len(names)!=len(members) or names!={p.name for p in source.iterdir()
                                        if p.is_file() and p.name!="SOURCE_MANIFEST.json"}:
        raise ValueError("complete reader member set")
    for r in members:
        if "/" in r["path"] or r["path"] in (".",".."):raise ValueError("reader basename")
        p=source/r["path"]
        if p.is_symlink():raise ValueError("reader symlink")
        b=p.read_bytes()
        if len(b)!=r["bytes"] or sha(b)!=r["sha256"]:raise ValueError("reader member mismatch")
    resource.setrlimit(resource.RLIMIT_CPU,(30,35))
    resource.setrlimit(resource.RLIMIT_AS,(805306368,805306368))
    resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
    # Only these independent reader modules are imported after identity/limit admission.
    from reader_io import Original,Report,require
    from reader_tapes import inspect_forwards,inspect_adjoints
    from reader_comparisons import inspect_references,inspect_comparisons,inspect_credit_and_guards,inspect_journal
    report=Report(out,50);start=time.monotonic();status=1
    env={"python":sys.version,"executable":str(pathlib.Path(sys.executable).resolve()),
         "executable_sha256":sha(pathlib.Path(sys.executable).resolve().read_bytes()),
         "platform":platform.platform(),"cpu":resource.getrlimit(resource.RLIMIT_CPU),
         "address_space":resource.getrlimit(resource.RLIMIT_AS),
         "file_size":resource.getrlimit(resource.RLIMIT_FSIZE),
         "reader_manifest_sha256":sha(raw),"reader_commit":args.reader_commit,
         "upstream_scientific_imports":0,"new_forward_calls":0,"new_reverse_calls":0,
         "new_reference_calls":0,"new_finite_differences":0}
    report.json("ADMISSION.json",{"status":"reader_source_verified","members":members,
                                 "environment":env,"arguments":vars(args)})
    try:
        original=Original(args.archive,args.original_root,report)
        journal=inspect_journal(original,report)
        traces,forwards=inspect_forwards(original,report)
        adjoints,reverse=inspect_adjoints(original,report,traces)
        refs,references=inspect_references(original,report)
        comparisons=inspect_comparisons(original,report,traces,adjoints,refs)
        guards=inspect_credit_and_guards(original,report,refs)
        result={"status":"passed","original_scientific_commit":
            "1449b6fe1fe9b5497fbf9b1e7d96af7dad158486",
            "original_source_manifest_sha256":
            "cc23dda8858cf16e2ab7d1179b49d824d366c19bcd09fea3a6716c9c68167047",
            "archive_payloads_verified":722,"archive_entries_verified":723,
            "journal":journal,"forwards":forwards,"adjoints":reverse,"references":references,
            "comparisons":comparisons,"guards":guards,"environment":env,
            "reader_wall_seconds":time.monotonic()-start,
            "scope":"Saved adjacent-row residuals/reductions, all original bytes and unchanged gates. "
                    "No scientific solver import/replay, new trajectory, reference solve, FD or training. "
                    "This is same-environment numerical readback, not a rigorous real/IEEE error bound."}
        report.json("RESULT.json",result);status=0
        print(json.dumps({"status":"passed","reader_wall_seconds":result["reader_wall_seconds"],
              "original_payloads":722,"forward_words":forwards["u_words"],
              "tangent_words":forwards["du_words"],"adjoint_words":reverse["adjoint_words"],
              "maxima":comparisons["maxima"],"external_constraint_diagnostic":
              guards["external_constraint_diagnostic"]},sort_keys=True),flush=True)
    except BaseException as exc:
        status=1
        failure={"status":"failed","exception":type(exc).__name__,"message":str(exc),
                 "traceback":traceback.format_exc(),"reader_wall_seconds":time.monotonic()-start,
                 "upstream_scientific_calls":0,"automatic_retry":False}
        try:report.json("FAILURE.json",failure)
        except BaseException as store_error:
            print("Reader failure metadata could not be saved: "+repr(store_error),file=sys.stderr,flush=True)
        print(failure["traceback"],file=sys.stderr,flush=True)
    finally:report.close()
    return status
if __name__=="__main__":raise SystemExit(main())
