#!/usr/bin/env python3
"""Observe fixed restoration inputs; no package installation, import, or wheel download."""
import concurrent.futures, email.parser, hashlib, html.parser, itertools, json, os
import pathlib, re, resource, stat, sys, threading, time, urllib.parse, urllib.request, zipfile

BASE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
OUT = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-metadata-20261218-v1")
START = time.monotonic()
END = START + 95
LOCK = threading.Lock()
HTTP_BYTES = 0
HTTP_CALLS = 0
REDIRECTS = []
OUTPUT_BYTES = 0
EVIDENCE = []
CREATED = False
R = {"schema": "hepta.encoder-science-restore-metadata.v1", "complete": False,
     "environment_restored": False, "model_imported": False, "wheel_bodies_downloaded": False,
     "network_retries": 0, "max_network_threads": 2, "packages": [], "existing_wheels": [],
     "original_records": [], "old_source_metadata": [], "failures": []}

def need(ok, label):
    if not ok:
        raise ValueError(label)

def check():
    need(time.monotonic() < END, "CHECKPOINT_95_SECONDS")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def save(name, raw):
    global OUTPUT_BYTES
    need(CREATED and name == pathlib.PurePosixPath(name).name and name not in ("", ".", ".."), "SAVE_NAME")
    with LOCK:
        need(OUTPUT_BYTES + len(raw) <= 16 * 1024 * 1024, "EVIDENCE_16_MIB")
        with (OUT / name).open("xb") as f:
            need(f.write(raw) == len(raw), "SHORT_WRITE")
        OUTPUT_BYTES += len(raw)
    item = {"path": name, "bytes": len(raw), "sha256": sha(raw)}
    with LOCK:
        EVIDENCE.append(item)
    return item

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def exact(path, limit):
    check()
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= limit, "REGULAR_SIZE")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        need(stamp(os.fstat(f.fileno())) == stamp(s), "OPEN_CHANGED")
        raw = f.read(limit + 1)
        need(len(raw) == s.st_size and stamp(os.fstat(f.fileno())) == stamp(s), "READ_CHANGED")
    need(stamp(path.lstat()) == stamp(s), "PATH_CHANGED")
    return raw, stamp(s)

HOSTS = {"pypi.org", "files.pythonhosted.org", "download.pytorch.org", "download-r2.pytorch.org"}

def url_ok(url):
    u = urllib.parse.urlsplit(url)
    need(u.scheme == "https" and u.hostname in HOSTS and not u.username and not u.password
         and u.port in (None, 443) and not u.query and not u.fragment, "PUBLIC_HTTPS_URL")
    return url

class Redirect(urllib.request.HTTPRedirectHandler):
    max_redirections = 3
    max_repeats = 2
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url_ok(newurl)
        with LOCK:
            need(len(REDIRECTS) < 16, "REDIRECT_HOP_CAP")
            REDIRECTS.append({"from": req.full_url, "status": code, "to": newurl})
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def http(url, name, limit, method="GET"):
    global HTTP_BYTES, HTTP_CALLS
    check()
    url_ok(url)
    with LOCK:
        HTTP_CALLS += 1
        need(HTTP_CALLS <= 32, "HTTP_CALL_CAP")
    row = {"url": url, "method": method, "complete": False}
    chunks = []
    try:
        req = urllib.request.Request(url, method=method, headers={"Accept-Encoding": "identity"})
        with urllib.request.build_opener(Redirect()).open(req, timeout=min(10, max(.01, END-time.monotonic()))) as response:
            row.update(status=response.status, final_url=url_ok(response.geturl()),
                       headers=dict(response.headers.items()))
            need(response.status == 200 and response.headers.get("Content-Encoding", "identity") == "identity", "HTTP_200_IDENTITY")
            while method != "HEAD":
                check()
                chunk = response.read(min(65536, limit + 1 - sum(map(len, chunks))))
                if not chunk:
                    break
                chunks.append(chunk)
                with LOCK:
                    HTTP_BYTES += len(chunk)
                    need(HTTP_BYTES <= 16 * 1024 * 1024, "HTTP_16_MIB")
                need(sum(map(len, chunks)) <= limit, "HTTP_FILE_CAP")
            row["complete"] = True
    except Exception as e:
        row["error"] = {"type": type(e).__name__, "message": str(e)[:2000], "status": getattr(e, "code", None), "headers": dict(getattr(e, "headers", {}) or {})}
        raise
    finally:
        raw = b"".join(chunks)
        row["body"] = save(name, raw)
        save(name + ".http.json", (json.dumps(row, sort_keys=True) + "\n").encode())
    return raw, row

def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()

def rank(filename, name, version, tags):
    if "/" in filename or not filename.endswith(".whl"):
        return None
    fields = filename[:-4].split("-")
    if len(fields) not in (5, 6) or norm(fields[0]) != norm(name) or fields[1] != version:
        return None
    triples = list(itertools.product(*(x.split(".") for x in fields[-3:])))
    need(len(triples) <= 64, "WHEEL_TAG_PRODUCT")
    found = [tags["-".join(x)] for x in triples if "-".join(x) in tags]
    return min(found) if found else None

class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            a = dict(attrs)
            if "href" in a:
                self.links.append(a)

def public_package(p, tags):
    name, version = p["name"], p["version"]
    if name in ("torch", "torchvision"):
        index = "https://download.pytorch.org/whl/cpu/" + name + "/"
        raw, api = http(index, name + ".index.html", 2 * 1024 * 1024)
        links = Links()
        links.feed(raw.decode("utf-8"))
        choices = []
        for link in links.links:
            full = urllib.parse.urljoin(index, link["href"])
            u = urllib.parse.urlsplit(full)
            filename = urllib.parse.unquote(pathlib.PurePosixPath(u.path).name)
            r = rank(filename, name, version, tags)
            if r is None:
                continue
            need("data-yanked" not in link, "CPU_WHEEL_YANKED")
            digest = urllib.parse.parse_qs(u.fragment).get("sha256", [])
            need(len(digest) == 1 and re.fullmatch("[0-9a-f]{64}", digest[0]), "CPU_WHEEL_SHA")
            choices.append((r, filename, urllib.parse.urlunsplit(u._replace(fragment="")), digest[0], None))
    else:
        raw, api = http("https://pypi.org/pypi/" + name + "/" + version + "/json", name + ".pypi.json", 2 * 1024 * 1024)
        data = json.loads(raw)
        need(norm(data["info"]["name"]) == norm(name) and data["info"]["version"] == version, "PYPI_IDENTITY")
        choices = []
        for x in data["urls"]:
            r = rank(x["filename"], name, version, tags)
            if r is None or x["yanked"] or x["packagetype"] != "bdist_wheel":
                continue
            need(type(x["size"]) is int and 0 < x["size"] < 1024 * 1024 * 1024
                 and re.fullmatch("[0-9a-f]{64}", x["digests"]["sha256"]), "PYPI_WHEEL_FIELDS")
            choices.append((r, x["filename"], x["url"], x["digests"]["sha256"], x["size"]))
    need(choices, "NO_FIXED_COMPATIBLE_WHEEL:" + name)
    choices.sort()
    chosen = choices[0]
    need(sum(x[0] == chosen[0] for x in choices) == 1, "AMBIGUOUS_BEST_WHEEL")
    _, filename, url, digest, size = chosen
    url_ok(url)
    if size is None:
        _, head = http(url, name + ".wheel_head.empty", 0, "HEAD")
        size = int(next(v for k, v in head["headers"].items() if k.lower() == "content-length"))
        need(0 < size < 1024 * 1024 * 1024, "CPU_WHEEL_SIZE")
    raw, meta = http(url + ".metadata", name + ".METADATA.original.txt", 262144)
    parsed = email.parser.BytesParser().parsebytes(raw)
    need(norm(parsed["Name"]) == norm(name) and parsed["Version"] == version, "METADATA_IDENTITY")
    if p.get("metadata"):
        need(len(raw) == p["metadata"]["bytes"] and sha(raw) == p["metadata"]["sha256"], "ORIGINAL_METADATA_MISMATCH:" + name)
    return {"name": name, "version": version, "filename": filename, "url": url, "bytes": size,
            "sha256": digest, "metadata": meta["body"], "api": api["body"],
            "original_metadata_exact": bool(p.get("metadata")), "wheel_body_verified": False}

def wheel_observation(w):
    path = BASE / "wheelhouse" / w["filename"]
    row = {"name": w["name"], "path": str(path), "expected_bytes": w["bytes"], "expected_sha256": w["sha256"]}
    try:
        check()
        s = path.lstat()
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size == w["bytes"], "WHEEL_REGULAR_SIZE")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
            need(stamp(os.fstat(f.fileno())) == stamp(s), "WHEEL_OPEN_CHANGED")
            h = hashlib.sha256()
            while True:
                check()
                chunk = f.read(1024 * 1024)
                if not chunk:
                    break
                h.update(chunk)
            need(h.hexdigest() == w["sha256"], "WHEEL_SHA256")
            f.seek(0)
            with zipfile.ZipFile(f) as z:
                infos = z.infolist()
                need(len(infos) <= 8192, "WHEEL_MEMBER_COUNT")
                candidates = [i for i in infos if len(pathlib.PurePosixPath(i.filename).parts) == 2
                              and i.filename.split("/")[0].endswith(".dist-info")
                              and i.filename.split("/")[1] == "METADATA"]
                need(len(candidates) == 1 and candidates[0].file_size == w["metadata"]["bytes"]
                     and candidates[0].file_size <= 262144 and not (candidates[0].flag_bits & 1), "WHEEL_METADATA")
                raw = z.read(candidates[0])
            need(sha(raw) == w["metadata"]["sha256"], "WHEEL_METADATA_SHA256")
            need(stamp(os.fstat(f.fileno())) == stamp(s), "WHEEL_FINAL_FSTAT")
        need(stamp(path.lstat()) == stamp(s), "WHEEL_FINAL_PATH_STAT")
        row.update(state="verified", bytes=s.st_size, sha256=h.hexdigest(), stat=stamp(s),
                   metadata=save(w["name"] + ".existing.METADATA.original.txt", raw))
    except FileNotFoundError:
        row["state"] = "missing"
    except Exception as e:
        row.update(state="not_verified", error={"type": type(e).__name__, "message": str(e)[:2000]})
    return row

def main():
    global CREATED
    need(len(sys.argv) == 3 and sys.version_info[:3] == (3, 12, 3)
         and sys.executable == "/usr/bin/python3.12" and sys.platform == "linux"
         and os.uname().machine == "x86_64" and os.confstr("CS_GNU_LIBC_VERSION") == "glibc 2.39", "SYSTEM_PYTHON_ARGS")
    system_raw, system_stat = exact(pathlib.Path(sys.executable), 16 * 1024 * 1024)
    need(len(system_raw) == 8014048 and sha(system_raw) == "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a", "SYSTEM_PYTHON_BYTES")
    R["system_python"] = {"bytes": len(system_raw), "sha256": sha(system_raw), "stat": system_stat}
    del system_raw
    own, own_stat = exact(pathlib.Path(__file__), 65536)
    need(sha(own) == sys.argv[1], "SOURCE_SHA")
    raw = sys.stdin.buffer.read(262145)
    need(len(raw) <= 262144 and sha(raw) == sys.argv[2], "STDIN_SHA")
    c = json.loads(raw)
    metadata_raw = c["metadata_original"].encode()
    runtime_raw = c["runtime_lock_original"].encode()
    reuse_raw = c["reuse_summary_original"].encode()
    need(sha(metadata_raw) == "3433c17dcd3227874871c29297f5e015c2eaccb33bf62028024d5b9f84b2653c" and sha(runtime_raw) == "d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623"
         and sha(reuse_raw) == "0e7f2b8c3d930e8831ea7dcb793e9fc5d9f5b404e3b46dd58722df307da04c04", "ORIGINAL_INPUTS")
    m, runtime, reuse = json.loads(metadata_raw), json.loads(runtime_raw), json.loads(reuse_raw)
    need(m["metadata_complete"] is True and m["dependency_closure"] is True, "ORIGINAL_CLOSURE")
    old = [x for x in m["packages"] if x["origin"] == "declared-existing-distribution"]
    wheels = [x for x in m["packages"] if x["origin"] == "public-wheel-metadata"]
    need(len(old) == 14 and len(wheels) == 24 and len(runtime["packages"]) == 39, "ORIGINAL_COUNTS")
    need(all(runtime["packages"][x["name"]] == x["version"] for x in old + wheels)
         and runtime["packages"]["pip"] == "24.0", "EXACT_VERSIONS")
    need(not BASE.is_symlink() and not (BASE / "wheelhouse").is_symlink()
         and not (BASE / "evidence").is_symlink(), "BASE_SYMLINK")
    OUT.mkdir(mode=0o700, exist_ok=False)
    CREATED = True
    save("source.original.py", own)
    save("input.original.json", raw)
    R.update(source={"bytes": len(own), "sha256": sha(own), "stat": own_stat},
             original_runtime_lock_sha256=sha(runtime_raw), limits={k: list(resource.getrlimit(getattr(resource, "RLIMIT_" + k))) for k in ("AS", "CPU", "FSIZE")})
    for p in old:
        try:
            body, observed_stat = exact(pathlib.Path(p["metadata"]["source_path"]), 262144)
            R["old_source_metadata"].append({"name": p["name"], "exists": True, "bytes": len(body),
                                            "sha256": sha(body), "stat": observed_stat,
                                            "matches_historical_metadata": len(body) == p["metadata"]["bytes"] and sha(body) == p["metadata"]["sha256"]})
        except FileNotFoundError:
            R["old_source_metadata"].append({"name": p["name"], "exists": False})
        record = next(x["record"] for x in reuse["distributions"] if x["name"] == p["name"])
        body, observed_stat = exact(BASE / "evidence" / ("reuse_" + p["name"] + ".RECORD.original.csv"), 2 * 1024 * 1024)
        need(len(body) == record["bytes"] and sha(body) == record["sha256"], "ORIGINAL_RECORD_IDENTITY")
        R["original_records"].append({"name": p["name"], "stat": observed_stat,
                                      "body": save(p["name"] + ".RECORD.original.csv", body)})
    for w in wheels:
        R["existing_wheels"].append(wheel_observation(w))
    tags = {tag: n for n, tag in enumerate(m["compatible_tags"])}
    need(len(tags) == 1067 and tags["cp312-cp312-manylinux_2_39_x86_64"] == 0, "FROZEN_TAGS")
    todo = old + [{"name": "pip", "version": "24.0"}]
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
        futures = {pool.submit(public_package, p, tags): p["name"] for p in todo}
        for future in concurrent.futures.as_completed(futures):
            try:
                R["packages"].append(future.result())
            except Exception as e:
                R["failures"].append({"name": futures[future], "type": type(e).__name__, "message": str(e)[:2000]})
    check()
    R["packages"].sort(key=lambda x: x["name"])
    R["complete"] = (len(R["packages"]) == 15 and not R["failures"]
                     and all(x["state"] in ("verified", "missing") for x in R["existing_wheels"]))
    R["existing_wheel_verified_bytes"] = sum(x.get("bytes", 0) for x in R["existing_wheels"] if x["state"] == "verified")
    R["official_new_wheel_declared_bytes"] = sum(x["bytes"] for x in R["packages"])

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        R["failures"].append({"stage": "main", "type": type(e).__name__, "message": str(e)[:2000]})
    R.update(http_calls=HTTP_CALLS, redirect_hops=REDIRECTS, http_body_bytes=HTTP_BYTES, evidence_bytes_before_receipt=OUTPUT_BYTES, evidence=sorted(EVIDENCE, key=lambda x: x["path"]), maxrss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
             elapsed_seconds=time.monotonic()-START, cpu_seconds=resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime)
    result = (json.dumps(R, sort_keys=True) + "\n").encode()
    if len(result) > 1024 * 1024:
        raise RuntimeError("RECEIPT_1_MIB")
    if CREATED:
        with (OUT / "receipt.json").open("xb") as f:
            need(f.write(result) == len(result), "RECEIPT_SHORT_WRITE")
    sys.stdout.buffer.write(result)
    sys.stdout.buffer.flush()
    raise SystemExit(0 if R["complete"] else 2)
