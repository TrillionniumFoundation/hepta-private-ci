"""Three fixed public GET acquisitions and one fixed local config copy, no retries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://huggingface.co/EleutherAI/pythia-14m/resolve/f1545025bb394553a7f4e547db0874886f05ef9c/"
REMOTE = (
    {"name":"tokenizer.json","bytes":2114042,"sha256":"870f4e2baa6b683221fa52004d5d6f40ab8c9d31961617304b78c910c2c3caf2"},
    {"name":"tokenizer_config.json","bytes":4834,"sha256":"eee017c5bd133137f45907bd0a6e781e2ccd1a533734b7ed2a2f2f4446659809"},
    {"name":"model.safetensors","bytes":28143920,"sha256":"116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1"})
CONFIG = {"name":"config.json","bytes":698,"sha256":"f97f966a66c444890ed461fff2a51eefb15d74303df05b948124719f199b0b17"}
MAX_REDIRECTS, BLOCK, SOCKET_TIMEOUT, WALL_SECONDS = 4, 1<<20, 15, 60


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def append_event(path, record):
    raw = (json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    require(len(raw) <= 8192, "fetch_event_cap")
    with Path(path).open("ab") as stream:
        require(stream.write(raw) == len(raw), "fetch_event_short_write")
        stream.flush()


def allowed_url(url):
    p = urllib.parse.urlsplit(url)
    host = p.hostname or ""
    require(p.scheme == "https" and p.port in (None,443) and p.username is None and
            p.password is None and not p.fragment, "fetch_https_only")
    require(host in ("huggingface.co","hf.co") or host.endswith(".huggingface.co") or
            host.endswith(".hf.co"), "fetch_redirect_host")
    return p


class NoAutomaticRedirects(urllib.request.HTTPRedirectHandler):
    def http_error_302(self, request, response, code, message, headers):
        raise urllib.error.HTTPError(request.full_url, code, "fetch_manual_redirect", headers, response)
    http_error_301 = http_error_303 = http_error_307 = http_error_308 = http_error_302


def open_final(opener, spec, record, started):
    url = BASE+spec["name"]
    while True:
        require(time.monotonic()-started < WALL_SECONDS, "fetch_global_wall_deadline")
        allowed_url(url)
        request = urllib.request.Request(url, method="GET", headers={"Accept":"application/octet-stream",
            "Accept-Encoding":"identity", "User-Agent":"HeptaRuntime-public-KL-assets-v1"})
        record["http_open_attempted"] += 1
        require(record["http_open_attempted"] <= 5, "fetch_http_open_cap")
        try:
            response = opener.open(request, timeout=SOCKET_TIMEOUT)
        except urllib.error.HTTPError as error:
            record["headers_observed"] += 1
            try:
                record["last_http_status"] = error.code
                require(error.code in (301,302,303,307,308), "fetch_http_error")
                record["redirect_attempted"] += 1
                require(record["redirect_attempted"] <= MAX_REDIRECTS, "fetch_redirect_cap")
                locations = error.headers.get_all("Location",[])
                require(len(locations) == 1 and 0 < len(locations[0]) <= 4096, "fetch_location")
                next_url = urllib.parse.urljoin(url,locations[0])
                p = allowed_url(next_url)
                record["redirects"].append({"status":error.code,"host":p.hostname,
                    "path_sha256":hashlib.sha256(p.path.encode()).hexdigest(),"query_recorded":False,
                    "intermediate_body_application_bytes_read":0})
                record["redirect_admitted"] += 1
                url = next_url
            finally:
                error.close()
        else:
            record["headers_observed"] += 1
            record["last_http_status"] = response.status
            return response


def rehash(path, spec, record):
    digest, size = hashlib.sha256(), 0
    with Path(path).open("rb") as stream:
        while True:
            block = stream.read(BLOCK)
            record["rehash_read_returned"] += 1
            record["rehash_bytes_returned"] += len(block)
            if not block:
                break
            size += len(block)
            require(size <= spec["bytes"], "fetch_rehash_cap")
            digest.update(block)
    require(size == spec["bytes"] and digest.hexdigest() == spec["sha256"], "fetch_rehash_identity")
    record["rehash_verified"] = True


def fetch_one(cache, out, spec, record, opener, started):
    partial, final = cache/(spec["name"]+".part"), cache/spec["name"]
    require(not partial.exists() and not final.exists() and not partial.is_symlink() and
            not final.is_symlink(), "fetch_create_only")
    digest = hashlib.sha256()
    record["acquisition_attempted"] += 1
    record["status"] = "started"
    begin, cpu = time.monotonic(), time.process_time()
    try:
        append_event(out/"FETCH_EVENTS.jsonl",{"event":"asset_started","name":spec["name"],"expected":spec})
        with open_final(opener,spec,record,started) as response:
            p = allowed_url(response.geturl())
            record["final_host"] = p.hostname
            require(response.status == 200, "fetch_status_not_200")
            require(response.headers.get("Content-Encoding","identity").lower() == "identity", "fetch_content_encoding")
            length = response.headers.get("Content-Length")
            record["declared_content_length"] = length
            require(length is None or (length.isdecimal() and int(length) == spec["bytes"]), "fetch_content_length")
            fd = os.open(partial,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,"wb") as stream:
                while True:
                    require(time.monotonic()-started < WALL_SECONDS, "fetch_global_wall_deadline")
                    record["body_read_attempted"] += 1
                    block = response.read(min(BLOCK,spec["bytes"]-record["body_bytes_returned"]+1))
                    record["body_read_returned"] += 1
                    record["body_bytes_returned"] += len(block)
                    require(record["body_bytes_returned"] <= spec["bytes"], "fetch_body_byte_cap")
                    if not block:
                        break
                    record["write_attempted"] += 1
                    written = stream.write(block)
                    record["write_returned"] += 1
                    record["disk_bytes_reported_written"] += written
                    digest.update(block[:written])
                    require(written == len(block), "fetch_short_write")
                    stream.flush()
                    append_event(out/"FETCH_EVENTS.jsonl",{"event":"chunk_written","name":spec["name"],
                        "body_bytes":record["body_bytes_returned"],"disk_bytes":record["disk_bytes_reported_written"],
                        "elapsed_seconds":time.monotonic()-started})
                stream.flush()
                os.fsync(stream.fileno())
        require(record["body_bytes_returned"] == record["disk_bytes_reported_written"] == spec["bytes"] and
                digest.hexdigest() == spec["sha256"], "fetch_complete_identity")
        os.link(partial,final,follow_symlinks=False)
        partial.unlink()
        require(final.stat().st_nlink == 1, "fetch_final_single_link")
        record["committed"] = True
        rehash(final,spec,record)
        record["status"] = "completed"
    finally:
        record["completed_write_prefix_sha256"] = digest.hexdigest()
        record["wall_seconds"] = time.monotonic()-begin
        record["cpu_seconds"] = time.process_time()-cpu


def main(args):
    source, cache, out = map(lambda x:Path(x).resolve(), (args.source,args.cache,args.out))
    started, cpu = time.monotonic(), time.process_time()
    before = identity(Path(__file__).read_bytes())
    record = {"schema":"pft.pythia-kl-fixed-assets-fetch.v1","status":"entered","assets":[],
        "source_before":before,"automatic_retry":False,"range_or_resume":False,
        "model_or_tokenizer_imports":0,"model_instances":0,"forwards":0,"package_installations":0,
        "canonical_origins":[BASE+x["name"] for x in REMOTE],
        "physical_network_bytes_including_headers_tls_dns":None,
        "body_scope":"Only final-response buffers returned to this program; redirect bodies are closed without read.",
        "disk_byte_scope":"Reported completed writes; interrupted writes may have an unreported tail.",
        "old_unknown_fetch_state":"unchanged; this new protocol records its additional acquisition cost",
        "errors":[],"local_config_copy":{"source_read_attempted":0,"source_read_returned":0,
            "source_bytes_read":0,"source_identity_validated":0,"write_attempted":0,"write_completed":0,
            "disk_bytes_reported_written":0,"rehash_read_returned":0,"rehash_bytes_returned":0},
        "max_http_open_attempts_total":15,
        "global_wall_seconds":WALL_SECONDS}
    for spec in REMOTE:
        record["assets"].append({"name":spec["name"],"expected":spec,"status":"not_started",
            **{key:0 for key in ("acquisition_attempted","http_open_attempted","headers_observed",
                "redirect_attempted","redirect_admitted","body_read_attempted","body_read_returned",
                "body_bytes_returned","write_attempted","write_returned","disk_bytes_reported_written",
                "rehash_read_returned","rehash_bytes_returned")},
            "redirects":[],"committed":False,"rehash_verified":False})
    try:
        for directory in (source,cache,out):
            require(directory.is_dir() and directory.is_absolute() and directory.resolve() == directory and
                    not directory.is_symlink(), "fetch_owned_absolute_directories")
        require(not any(cache.iterdir()) and not (out/"FETCH_EVENTS.jsonl").exists(), "fetch_empty_cache_and_new_events")
        config_record = record["local_config_copy"]
        config_record["source_read_attempted"] += 1
        with (source/"config.json").open("rb") as stream:
            config_raw = stream.read(CONFIG["bytes"]+1)
        config_record["source_read_returned"] += 1
        config_record["source_bytes_read"] += len(config_raw)
        require(identity(config_raw) == {k:CONFIG[k] for k in ("bytes","sha256")}, "fetch_local_config_source")
        config_record["source_identity_validated"] = 1
        config_record["write_attempted"] = 1
        fd = os.open(cache/"config.json", os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,"wb") as stream:
            written = stream.write(config_raw)
            config_record["disk_bytes_reported_written"] = written
            require(written == len(config_raw), "fetch_config_short_write")
            stream.flush()
            os.fsync(stream.fileno())
        config_record["write_completed"] = 1
        rehash(cache/"config.json",CONFIG,config_record)
        opener = urllib.request.build_opener(NoAutomaticRedirects(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        # Normal provider proxy settings are inherited; no token, cookie or Authorization header is added.
        for spec,child in zip(REMOTE,record["assets"]):
            fetch_one(cache,out,spec,child,opener,started)
        require(all(x["status"] == "completed" and x["rehash_verified"] for x in record["assets"]), "fetch_full_asset_roster")
        require(sum(x["body_bytes_returned"] for x in record["assets"]) == 30262796, "fetch_total_body_bytes")
        record["status"] = "completed_fixed_public_assets"
    except BaseException as error:
        record["status"] = "failed"
        for child in record["assets"]:
            if child["status"] == "started":
                child["status"] = "failed"
        own_code = str(error) if isinstance(error,ValueError) and str(error).startswith("fetch_") else None
        reason = getattr(error,"reason",None)
        record["errors"].append({"type":type(error).__name__,"bounded_code":own_code,
            "http_status":error.code if isinstance(error,urllib.error.HTTPError) else None,
            "reason_type":type(reason).__name__ if reason is not None else None,
            "errno":getattr(reason,"errno",getattr(error,"errno",None)),
            "raw_error_text_retained":False,"raw_text_omission_reason":"may contain signed redirect queries"})
    finally:
        try:
            record["source_after"] = identity(Path(__file__).read_bytes())
            record["source_unchanged"] = record["source_after"] == before
            if not record["source_unchanged"]:
                record["status"] = "failed"
        except BaseException as error:
            record["source_unchanged"] = False
            record["status"] = "failed"
            record["errors"].append({"type":type(error).__name__,"bounded_code":"fetch_source_after_failed"})
        record["cost_before_receipt"] = {"wall_seconds":time.monotonic()-started,
            "cpu_seconds":time.process_time()-cpu,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "scope":"nested in complete fetch child; not additive to wait4"}
        raw = (json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        require(len(raw) <= 65536, "fetch_result_cap")
        try:
            with (out/"FETCH_RESULT.json").open("xb") as stream:
                require(stream.write(raw) == len(raw), "fetch_result_short_write")
                stream.flush()
        except BaseException as error:
            record["receipt_write_error"] = type(error).__name__
            record["status"] = "failed"
            raw = (json.dumps(record,sort_keys=True,allow_nan=False)+"\n").encode()
        print(raw.decode(),end="",flush=True)
    return 0 if record["status"] == "completed_fixed_public_assets" else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("source","cache","out"):
        parser.add_argument("--"+name,required=True)
    raise SystemExit(main(parser.parse_args()))
