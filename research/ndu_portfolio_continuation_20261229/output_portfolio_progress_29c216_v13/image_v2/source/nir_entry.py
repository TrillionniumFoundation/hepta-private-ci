"""Shared lifecycle only; it does not import either scientific implementation."""
import argparse, io, os, signal, sys, traceback, zipfile
from pathlib import Path
import nir_contract as C
import nir_io as I

def main(role,handler):
    limits=C.LIMITS[role];clock=I.Clock(limits);writer=None;before=None;passed=False;failure=None;code=1
    args=None;source=None
    try:
        clock.setup()
        parser=argparse.ArgumentParser()
        parser.add_argument("--manifest-sha256",required=True)
        parser.add_argument("--review",required=True)
        parser.add_argument("--review-sha256",required=True)
        args=parser.parse_args()
        source=Path(__file__).resolve().parent
        I.require(source==C.SOURCE,"Unique installed source namespace")
        I.require(len(args.manifest_sha256)==64 and len(args.review_sha256)==64,"Complete SHA256 identities")
        output=C.TASK_ROOT/("producer_once" if role=="producer" else "saved_once")
        writer=I.Writer(output,limits)
        raw,meta=I.read(args.review,1024**2);I.require(meta["sha256"]==args.review_sha256,"Root review original pin")
        writer.put("ROOT_REVIEW.original.json",raw);review=I.review(raw,role,args.manifest_sha256)
        before=I.source_snapshot(source,args.manifest_sha256);writer.json("SOURCE_BEFORE.json",before)
        writer.json("REQUEST.json",dict(schema=C.SCHEMA+"."+role+"-request",role=role,
            source_manifest_sha256=args.manifest_sha256,argv=sys.argv,review=I.pin(raw),limits=limits))
        source_zip,_=I.read(C.TASK_ROOT/"SOURCE_ORIGINALS.zip",C.SOURCE_MAX+65536,review["source_archive"])
        with zipfile.ZipFile(io.BytesIO(source_zip)) as z:
            expected={r["relative"]:r for r in before["members"]}
            I.require(len(z.namelist())==len(expected) and set(z.namelist())==set(expected),"Whole installed source ZIP")
            for name,row in expected.items():I.require(I.exact(I.pin(z.read(name)),{k:row[k] for k in ("bytes","sha256")}),"Source ZIP complete original")
        writer.put("SOURCE_ORIGINALS.zip",source_zip)
        result=handler(source,args.manifest_sha256,review,writer)
        writer.json("RESULT.json",result)
        passed=result["observations_complete"] is True if role=="producer" else result["passed"] is True
        code=0 if passed else 1
    except BaseException as exc:
        clock.close()
        failure=dict(type=type(exc).__name__,message=str(exc),traceback=traceback.format_exc())
        if writer is not None:
            try:writer.json("FAILURE.json",failure)
            except BaseException as close_exc:sys.stderr.write("FAILURE_RETENTION_ERROR "+repr(close_exc)+"\n")
        sys.stderr.write(failure["traceback"])
        passed=False;code=1
    finally:
        clock.close()
        if writer is not None:
            if before is not None:
                try:
                    after=I.source_snapshot(source,args.manifest_sha256)
                    writer.json("SOURCE_AFTER.json",after)
                    I.require(I.exact(before,after),"Complete source changed during role")
                except BaseException as exc:
                    passed=False;code=1
                    try:writer.json("SOURCE_CLOSE_FAILURE.json",dict(type=type(exc).__name__,message=str(exc)))
                    except BaseException:pass
            try:
                report=writer.finish(passed,dict(schema=C.SCHEMA+".role-process",role=role,passed=passed,
                    exit_code=code,clock=clock.record(),failure=failure,
                    raw_reservations_before_close=dict(names=writer.state[0],bytes=writer.state[1],refunds=0),
                    scheduler_observation_not_claimed=True))
                print(I.jb(dict(schema=C.SCHEMA+".terminal",role=role,passed=passed,archive=report["archive"])).decode(),end="",flush=True)
            except BaseException:
                passed=False;code=1
                sys.stderr.write(traceback.format_exc())
        # Keep the hard close timer armed through interpreter shutdown.
    return code

