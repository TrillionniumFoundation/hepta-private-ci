"""Download only explicitly frozen missing wheel ranges; preserve the failed first attempt."""
import concurrent.futures as cf
import hashlib, json, os, re, stat, sys, threading, time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-missing-20261218-v3")
START = time.monotonic()
DEADLINE = START
ABORT = threading.Event()
PACKAGES = {}

def need(ok, code):
    if not ok:
        raise RuntimeError(code)

def check():
    need(time.monotonic() < DEADLINE, "DOWNLOAD_SHARED_DEADLINE")
    need(not ABORT.is_set(), "PHASE_ABORTED")

def fp(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def save(name, value):
    raw = encode(value)
    need(len(raw) <= 262144, "DOWNLOAD_METADATA_FILE_BOUND")
    path = ROOT/"download_records"/name
    with path.with_name(path.name+".preparing").open("xb") as f:
        need(f.write(raw) == len(raw), "METADATA_SHORT_WRITE")
        f.flush()
        os.fsync(f.fileno())
    os.rename(f.name,path)
    return pin(raw)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def location(url):
    u = urlsplit(url)
    need(u.scheme == "https" and u.hostname in {"files.pythonhosted.org","download-r2.pytorch.org"}
         and u.port in (None,443) and not u.username and not u.password and not u.query and not u.fragment,
         "FROZEN_PUBLIC_URL")
    return u

def disk_hash(path, size):
    h, count = hashlib.sha256(), 0
    fd = os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(path.resolve() == path and stat.S_ISREG(before.st_mode) and before.st_nlink == 1
             and before.st_size == size, "PART_REGULAR_SIZE")
        while count <= size:
            check()
            block = os.read(fd,min(65536,size+1-count))
            if not block:
                break
            h.update(block)
            count += len(block)
        after = os.fstat(fd)
        need(count == size and fp(before) == fp(after) == fp(os.stat(path,follow_symlinks=False)),
             "PART_CHANGED")
        return {"bytes":count,"sha256":h.hexdigest(),"stat":fp(after)}
    finally:
        os.close(fd)

def transfer(spec):
    row = dict(spec,attempted=False,complete=False,response_admitted=False,read_bytes=0,written_bytes=0,
               retained_path=None,partial_identity_verified=False,request_attempts=0)
    started, h = time.monotonic(), hashlib.sha256()
    try:
        check()
        w = PACKAGES[spec["name"]]
        location(w["url"])
        headers = {"Accept-Encoding":"identity","User-Agent":"hepta-fixed-wheel-restoration/1"}
        if spec["method"] == "range_get":
            headers["Range"] = "bytes=%d-%d" % (spec["first"],spec["last"])
        if w["etag"] is not None:
            headers["If-Match"] = w["etag"]
        if w["last_modified"] is not None:
            headers["If-Unmodified-Since"] = w["last_modified"]
        row.update(attempted=True,request_attempts=1,url=w["url"],request_headers=headers)
        opener = build_opener(NoRedirect)
        with opener.open(Request(w["url"],headers=headers),timeout=min(20,max(.01,DEADLINE-time.monotonic()))) as response:
            keys = ("Content-Length","Content-Range","Content-Encoding","Transfer-Encoding","ETag",
                    "Last-Modified","Retry-After","Date","Accept-Ranges")
            observed = {key:response.headers.get_all(key,[]) for key in keys}
            row["response"] = {"status":response.status,"final_url":response.geturl(),"headers":observed}
            need(response.geturl() == w["url"], "EXACT_ORIGIN")
            need(observed["Content-Length"] == [str(spec["bytes"])]
                 and observed["Content-Encoding"] in ([],["identity"])
                 and not observed["Transfer-Encoding"], "IDENTITY_LENGTH")
            if spec["method"] == "range_get":
                need(response.status == 206 and observed["Content-Range"] ==
                     ["bytes %d-%d/%d" % (spec["first"],spec["last"],w["bytes"])],"EXACT_RANGE_206")
            else:
                need(response.status == 200 and not observed["Content-Range"],"EXACT_FULL_200")
            need(w["etag"] is None or observed["ETag"] == [w["etag"]],"FROZEN_CPU_ETAG")
            need(w["last_modified"] is None or observed["Last-Modified"] == [w["last_modified"]],
                 "FROZEN_CPU_LAST_MODIFIED")
            row["response_admitted"] = True
            partial = ROOT/"parts"/(spec["id"]+".partial")
            row["retained_path"] = str(partial)
            with partial.open("xb") as target:
                while row["read_bytes"] <= spec["bytes"]:
                    check()
                    block = response.read(min(65536,spec["bytes"]+1-row["read_bytes"]))
                    if not block:
                        break
                    row["read_bytes"] += len(block)
                    need(row["read_bytes"] <= spec["bytes"],"BODY_LONG")
                    need(target.write(block) == len(block),"BODY_SHORT_WRITE")
                    h.update(block)
                    row["written_bytes"] += len(block)
                need(row["read_bytes"] == row["written_bytes"] == spec["bytes"],"BODY_INCOMPLETE")
                target.flush()
                os.fsync(target.fileno())
            found = disk_hash(partial,spec["bytes"])
            need(found["sha256"] == h.hexdigest(),"PART_STREAM_DISK_HASH")
            final = ROOT/"parts"/(spec["id"]+".part")
            os.rename(partial,final)
            row["retained_path"] = str(final)
            final.chmod(0o444)
            need(found["bytes"] == final.stat().st_size,"RENAMED_PART_SIZE")
            found["stat"] = fp(final.stat())
            row.update(complete=True,partial_identity_verified=True,disk_identity=found)
    except BaseException as exc:
        ABORT.set()
        row["error"] = {"type":type(exc).__name__,"code":str(exc)[:1024],
                        "http_status":getattr(exc,"code",None)}
        if getattr(exc,"headers",None) is not None:
            row["error"]["headers"] = {k:exc.headers.get_all(k,[]) for k in
                ("Content-Length","Content-Range","ETag","Last-Modified","Retry-After","Location")}
        if hasattr(exc,"close"):
            exc.close()
    finally:
        row.update(elapsed_seconds=time.monotonic()-started,streamed_sha256_before_exception=h.hexdigest(),
                   streamed_bytes_before_exception=row["written_bytes"])
        try:
            record = save(spec["id"]+".json",row)
        except BaseException:
            ABORT.set()
            raise
    return {"id":spec["id"],"complete":row["complete"],"written_bytes":row["written_bytes"],
            "request_attempts":row["request_attempts"],"record":record}

def main():
    global DEADLINE,PACKAGES
    need(len(sys.argv)==4 and all(re.fullmatch("[0-9a-f]{64}",x) for x in sys.argv[1:3])
         and sys.argv[3].isdigit(),"BOUND_ARGUMENTS")
    need(sys.platform=="linux" and sys.version_info[:3]==(3,12,3),"FROZEN_PYTHON")
    source=Path(__file__)
    need(source.resolve()==source and hashlib.sha256(source.read_bytes()).hexdigest()==sys.argv[1],
         "SOURCE_IDENTITY")
    raw=(ROOT/"evidence/continuation_plan.original.json").read_bytes()
    need(len(raw)<=262144 and hashlib.sha256(raw).hexdigest()==sys.argv[2],"CONTINUATION_PLAN_IDENTITY")
    plan=json.loads(raw)
    fixed_raw=(ROOT/"evidence/fixed_plan.original.json").read_bytes()
    need(hashlib.sha256(fixed_raw).hexdigest()=="24c83f92428be7766742f509e88a4274cadc1398ec36c87558de2221b26a7136",
         "ORIGINAL_FIXED_PLAN")
    fixed=json.loads(fixed_raw)
    need(plan["schema"]=="hepta.encoder.fixed39-missing-continuation-plan.v2"
         and plan["root"]==str(ROOT) and plan["limits"]["network_threads"]==4
         and plan["limits"]["range_max_bytes"]==8388608
         and plan["limits"]["download_seconds"]==360,"EXPLICIT_NEW_DOWNLOAD_SCOPE")
    previous_raw=(ROOT/"evidence/previous_continuation_plan.original.json").read_bytes()
    need(pin(previous_raw)==plan["previous_continuation_plan"] and len(previous_raw)==15261
         and hashlib.sha256(previous_raw).hexdigest()==
         "21a03f7f91902751e27f9bafb35a5c261076d836d8bc3f4d73033e87e228235c","SECOND_FIXED_PLAN")
    previous_plan=json.loads(previous_raw)
    seconds=int(sys.argv[3])/1000
    need(0<seconds<=360,"SUPERVISED_DOWNLOAD_WINDOW")
    DEADLINE=START+seconds
    PACKAGES={w["name"]:w for w in fixed["packages"]}
    accepted=plan["reused_original_part_ids"]
    need(type(accepted) is list and len(accepted)==len(set(accepted))
         and all(type(x) is str for x in accepted),"UNIQUE_REUSED_IDS")
    selected=set(accepted)
    old=fixed["parts"]
    need(selected <= {p["id"] for p in old},"ONLY_ORIGINAL_PART_IDS")
    expected=[]
    for p in old:
        if p["id"] in selected:
            continue
        previous=expected[-1] if expected else None
        if previous is not None and previous["name"]==p["name"] and previous["last"]+1==p["first"] and previous["bytes"]+p["bytes"]<=8388608:
            previous["last"]=p["last"];previous["bytes"]+=p["bytes"];previous["original_part_ids"].append(p["id"])
        else:
            expected.append({"id":"c%03d"%len(expected),"name":p["name"],"first":p["first"],
                "last":p["last"],"bytes":p["bytes"],"method":p["method"],"original_part_ids":[p["id"]]})
    need(accepted==previous_plan["reused_original_part_ids"] and expected==previous_plan["network_requests"]
         and len(expected)==34 and sum(p["bytes"] for p in old if p["id"] in selected)==
         plan["reused_original_part_bytes"]==previous_plan["reused_original_part_bytes"]==57905786,
         "EXACT_PREVIOUS_34_REQUESTS")
    done=plan["reused_continuation_request_ids"]
    need(type(done) is list and len(done)==len(set(done))==24 and all(type(x) is str for x in done),
         "UNIQUE_SECOND_REUSED_IDS")
    done_set=set(done)
    need(done==[p["id"] for p in expected if p["id"] in done_set]
         and sum(p["bytes"] for p in expected if p["id"] in done_set)==
         plan["reused_continuation_request_bytes"]==168127699,"EXACT_SECOND_REUSED_COVERAGE")
    expected=[p for p in expected if p["id"] not in done_set]
    need(expected==plan["network_requests"] and len(expected)==10
         and sum(p["bytes"] for p in expected)==plan["network_body_bytes"]==59617985
         and plan["network_body_bytes"]+plan["reused_continuation_request_bytes"]+
         plan["reused_original_part_bytes"]==285651470,"EXACT_REMAINING_TEN_ONLY")
    need(plan["limits"]["logical_GET_requests"]==len(expected),"EXACT_NEW_REQUEST_COUNT")
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(transfer,expected))
    complete=all(r["complete"] for r in rows)
    result={"schema":"hepta.encoder.fixed39-missing-download.v2","complete":complete,
        "source_sha256":sys.argv[1],"plan_sha256":sys.argv[2],"fixed_plan_sha256":hashlib.sha256(fixed_raw).hexdigest(),
        "logical_requests":sum(r["request_attempts"] for r in rows),
        "written_bytes":sum(r["written_bytes"] for r in rows),"planned_bytes":plan["network_body_bytes"],
        "original_part_ids_not_requested":accepted,"previous_request_ids_not_requested":done,
        "previous_plan_sha256":hashlib.sha256(previous_raw).hexdigest(),"elapsed_seconds":time.monotonic()-START,
        "parts":rows,"retries":0,"automatic_next_stage":False}
    save("receipt.json",result)
    print(encode(result).decode(),end="")
    return 0 if complete else 2

if __name__ == "__main__":
    raise SystemExit(main())
