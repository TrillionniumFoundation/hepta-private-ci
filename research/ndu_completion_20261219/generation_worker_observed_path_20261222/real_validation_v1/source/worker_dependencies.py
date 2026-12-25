"""One create-only public dependency copy; fixed lock graph, zero compiler/model processes."""
from hashlib import sha256
from pathlib import Path
import json
import os
import ssl
import sys
import time
import tomllib
import urllib.error
import urllib.request
import byte_inputs as bio
from byte_inputs import (ROOT, SOURCE, PYTHON, require, check_time, raw_file, read_file,
    file_identity, source_identities, write_new, IO, CLEANUP, close_one)
import owned_cache
import worker_inputs as inputs
from worker_disk import WorkerDisk

STATE = {"active": None, "copied": {}, "local_observations": [], "fetches": [],
         "payload_bytes": 0, "network_payload_bytes": 0, "network_returned_bytes": 0,
         "network_read_calls": 0, "cleanup_errors": []}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "fixed dependency URL: redirect rejected", headers, fp)


def graph_gate(plan, deadline):
    graph = json.loads(raw_file(SOURCE / "LOCK_GRAPH.json", deadline))
    require(file_identity(SOURCE / "LOCK_GRAPH.json", deadline) == plan["graph_file_pin"],
            "fixed_lock_graph_bytes")
    path = inputs.BASE_TREE / "codex-rs/Cargo.lock"
    raw = raw_file(path, deadline)
    require({"bytes": len(raw), "sha256": sha256(raw).hexdigest()} == plan["lock_pin"],
            "original_Cargo_lock_complete_bytes")
    pkgs = tomllib.loads(raw.decode("utf-8"))["package"]
    todo = [p for p in pkgs if p["name"] == "codex-hepta-infer-worker-host"]
    require(len(todo) == 1, "one_real_worker_host_lock_root")
    selected = {}
    def key(p):
        return (p["name"], p["version"], p.get("source"))
    while todo:
        check_time(deadline)
        p = todo.pop()
        if key(p) in selected:
            continue
        selected[key(p)] = {"name": p["name"], "version": p["version"],
            "source": p.get("source"), "checksum": p.get("checksum"),
            "deps": p.get("dependencies", [])}
        require(len(selected) <= 1525, "finite_lock_graph")
        for d in p.get("dependencies", []):
            words = d.split(" ", 2)
            matches = [q for q in pkgs if q["name"] == words[0] and
                (len(words) < 2 or q["version"] == words[1]) and
                (len(words) < 3 or q.get("source") == words[2][1:-1])]
            require(len(matches) == 1, "unambiguous_fixed_lock_edge")
            todo.append(matches[0])
    expected = {key(p): p for p in graph["packages"]}
    require(selected == expected and len(selected) == 1262, "complete_lock_graph_superset")
    registry = [p for p in selected.values() if (p["source"] or "").startswith("registry+")]
    require(len(registry) == 1087 and all(p["source"] ==
        "registry+https://github.com/rust-lang/crates.io-index" for p in registry),
        "single_fixed_public_registry")
    for p in registry:
        rel = "registry/cache/" + plan["registry_id"] + "/" + p["name"] + "-" + p["version"] + ".crate"
        require(plan["copied_files"][rel]["sha256"] == p["checksum"], "every_locked_archive")
    require(len(plan["copied_files"]) == 2268, "complete_dependency_file_plan")


def copy_file(row, dest, deadline):
    source = Path(row["source"])
    st = source.lstat()
    require(st.st_size <= 64 * 1024 ** 2 and
            st.st_size <= 384 * 1024 ** 2 - STATE["payload_bytes"], "copy_extent_reservation")
    stream, primary = dest.open("xb"), None
    try:
        pin, _, identity = read_file(source, deadline, 64 * 1024 ** 2,
            dest=stream, single=row["source_single_link"])
        observation = {"source": str(source), "pin": pin, "metadata": identity,
                       "single_link": row["source_single_link"], "expected_sha256": row["sha256"]}
        STATE["local_observations"].append(observation)
        require(pin["sha256"] == row["sha256"] and
                (row["bytes"] is None or pin["bytes"] == row["bytes"]), "complete_copy_source_pin")
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        close_one(stream, primary)
    require(file_identity(dest, deadline) == pin, "copied_bytes_full_reread")
    return pin


def fetch_one(row, dest, deadline):
    require(len(STATE["fetches"]) < 148, "fixed_single_GET_count")
    url = row["source"]
    require(url.startswith("https://static.crates.io/crates/") and
            "?" not in url and "#" not in url, "only_fixed_public_archive_URL")
    record = {"url": url, "started": False, "http_status": None, "content_length": None,
        "returned_bytes": 0, "written_bytes": 0, "eof": False, "first_error": None,
        "response_close_returned": False, "output_close_returned": False, "cleanup_errors": []}
    STATE["fetches"].append(record)
    start = time.monotonic()
    response = output = None
    primary = None
    digest = sha256()
    try:
        check_time(deadline)
        request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"}, method="GET")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
            urllib.request.HTTPSHandler(context=ssl.create_default_context()))
        record["started"] = True
        try:
            response = opener.open(request, timeout=min(15, max(0.001, deadline-time.monotonic())))
        except urllib.error.HTTPError as exc:
            response = exc
            raise
        record["http_status"] = response.status
        require(response.status == 200 and response.geturl() == url, "one_fixed_HTTP_200")
        require(response.headers.get("Content-Encoding", "identity") == "identity",
                "no_HTTP_content_decoding")
        lengths = response.headers.get_all("Content-Length", [])
        require(len(lengths) <= 1, "one_content_length")
        cap = min(64 * 1024 ** 2, 384 * 1024 ** 2 - STATE["payload_bytes"],
                  256 * 1024 ** 2 - STATE["network_payload_bytes"])
        if lengths:
            require(lengths[0].isascii() and lengths[0].isdigit() and len(lengths[0]) <= 10,
                    "bounded_content_length")
            record["content_length"] = int(lengths[0])
            require(record["content_length"] <= cap, "HTTP_extent_reservation")
        output = dest.open("xb")
        while True:
            check_time(deadline)
            remaining = cap - record["written_bytes"]
            amount = min(65536, remaining) if remaining else 1
            STATE["network_read_calls"] += 1
            require(STATE["network_read_calls"] <= 200000, "network_read_count")
            chunk = response.read(amount)
            record["returned_bytes"] += len(chunk)
            STATE["network_returned_bytes"] += len(chunk)
            require(len(chunk) <= amount and STATE["network_returned_bytes"] <=
                    256 * 1024 ** 2 + 148, "returned_network_limit")
            check_time(deadline)
            if not chunk:
                record["eof"] = True
                break
            require(len(chunk) <= remaining, "dependency_payload_cap_no_prefix_success")
            require(len(chunk) <= bio.WRITE_CAP - IO["write_bytes"], "download_write_reservation")
            n = output.write(chunk)
            IO["write_bytes"] += n
            IO["write_calls"] += 1
            record["written_bytes"] += n
            STATE["network_payload_bytes"] += n
            require(n == len(chunk), "complete_download_write")
            digest.update(chunk)
        require(record["content_length"] is None or record["written_bytes"] == record["content_length"],
                "full_HTTP_length")
        record["actual_sha256"] = digest.hexdigest()
        require(record["actual_sha256"] == row["sha256"], "original_lock_archive_checksum")
        output.flush()
        os.fsync(output.fileno())
    except BaseException as exc:
        primary = exc
        record["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
        raise
    finally:
        for stream, flag in ((output, "output_close_returned"), (response, "response_close_returned")):
            if stream is not None:
                try:
                    stream.close()
                    record[flag] = True
                except BaseException as exc:
                    record["cleanup_errors"].append({"type": type(exc).__name__, "message": str(exc)})
        record["elapsed_ns"] = int((time.monotonic() - start) * 1000000000)
        if record["cleanup_errors"] and primary is None:
            raise RuntimeError("dependency_GET_close_failed")
    pin = {"bytes": record["written_bytes"], "sha256": digest.hexdigest()}
    require(file_identity(dest, deadline) == pin, "full_download_reread")
    return pin


def main(binding, start, freeze_sha):
    deadline, final_deadline = start + 540, start + 580
    inputs.DEPS.mkdir(mode=0o700)
    inputs.CACHE.mkdir(mode=0o700)
    result = {"schema": "ndu.worker.dependency-copy.v1", "passed": False, "first_error": None,
        "source_freeze_sha256": freeze_sha, "cache_root": str(inputs.CACHE),
        "model_calls": 0, "compiler_calls": 0, "registry_packages": 1087,
        "lock_sha256": "71937635d074a715049bac1a4bbbfd042423414f91c2652e0d758849739dd756",
        "bootstrap_IO": binding["_bootstrap_IO"], "cleanup_errors": []}
    before = prior = old_cache = meter = None
    try:
        require(Path(sys.executable).resolve() == PYTHON, "fixed_dependency_Python")
        before = source_identities(binding, deadline)
        prior, _, old_cache = inputs.actual_parent(deadline)
        owned_cache.check_owned_snapshot(old_cache, deadline)
        old_auth = json.loads(raw_file(SOURCE / "ORIGINAL_BUILD_AUTH.json", deadline))
        link = json.loads(old_auth["inspection_stdout_utf8"])["links"][0]["metadata_before"]
        meter = WorkerDisk(link, prior["lineage"]["license_target_metadata"], deadline)
        plan = json.loads(raw_file(SOURCE / "DEPENDENCY_PLAN.json", deadline))
        graph_gate(plan, deadline)
        bio.READ_CAP -= 256 * 1024 ** 2 + 148
        for relative, row in plan["copied_files"].items():
            check_time(deadline)
            STATE["active"] = relative
            dest = inputs.CACHE / relative
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if row["method"] == "official_single_get":
                pin = fetch_one(row, dest, deadline)
            else:
                require(row["method"] in ("original_owned_copy", "personal_archive_copy"), "fixed_copy_role")
                pin = copy_file(row, dest, deadline)
            STATE["payload_bytes"] += pin["bytes"]
            STATE["copied"][relative] = pin
            require(STATE["payload_bytes"] <= 384 * 1024 ** 2, "whole_copied_payload_cap")
        STATE["active"] = None
        require(len(STATE["copied"]) == 2268 and len(STATE["fetches"]) == 148, "all_planned_sources_once")
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = {"type": type(exc).__name__, "message": str(exc)}
    def check(name, callback):
        try:
            callback()
        except BaseException as exc:
            error = {"phase": name, "type": type(exc).__name__, "message": str(exc)}
            result["cleanup_errors"].append(error)
            result["first_error"] = result["first_error"] or error
            result["passed"] = False
    def after_sources():
        result["source_after"] = source_identities(binding, final_deadline)
        require(before is not None and result["source_after"] == before, "dependency_source_before_after")
    def local_after():
        for row in STATE["local_observations"]:
            pin, _, identity = read_file(row["source"], final_deadline, 64 * 1024 ** 2,
                                        single=row["single_link"])
            require(pin == row["pin"] and identity == row["metadata"], "copied_source_before_after")
    def copy_after():
        actual_names = set()
        for directory, dirs, files in os.walk(inputs.CACHE, followlinks=False):
            check_time(final_deadline)
            require(not any((Path(directory) / n).is_symlink() for n in dirs), "no_cache_directory_link")
            for n in files:
                actual_names.add((Path(directory) / n).relative_to(inputs.CACHE).as_posix())
                require(len(actual_names) <= 2268, "cache_complete_file_count")
        if result["passed"]:
            require(actual_names == set(STATE["copied"]), "exact_complete_cache_inventory")
        for rel, pin in STATE["copied"].items():
            require(file_identity(inputs.CACHE / rel, final_deadline) == pin, "complete_owned_copy_after")
    check("source", after_sources)
    check("local_inputs", local_after)
    check("owned_files", copy_after)
    if old_cache is not None:
        check("original_owned_cache", lambda: owned_cache.check_owned_snapshot(old_cache, final_deadline))
    if meter is not None:
        check("aggregate_disk", lambda: meter.sample(meter.assets, final_deadline, strict=True))
    check("Python_cleanup", lambda: require(not CLEANUP, "no_dependency_cleanup_error"))
    try:
        manifest = {"schema": "ndu.worker.fixed-cache-files.v1", "cache_root": str(inputs.CACHE),
            "plan_sha256": file_identity(SOURCE / "DEPENDENCY_PLAN.json", final_deadline)["sha256"],
            "files": STATE["copied"]}
        result["cache_manifest"] = inputs.metadata(inputs.DEPS / "CACHE_MANIFEST.json", manifest)
        require(json.loads(raw_file(inputs.DEPS / "CACHE_MANIFEST.json", final_deadline)) == manifest,
                "dependency_manifest_full_readback")
        result.update(source_before=before, copied_files=len(STATE["copied"]),
            acquisition=STATE, original_cache_checks=owned_cache.CHECKS, IO=dict(IO),
            disk_accounting=None if meter is None else meter.report(),
            elapsed_ns_before_result=int((time.monotonic()-start)*1000000000))
        inputs.metadata(inputs.DEPS / "RESULT.json", result)
        raw = raw_file(inputs.DEPS / "RESULT.json", final_deadline, 8 * 1024 ** 2)
        require(json.loads(raw) == result, "dependency_result_full_readback")
        if meter is not None:
            meter.sample(meter.assets, final_deadline, strict=True)
        print(json.dumps({"passed": result["passed"], "files": result["copied_files"],
            "bytes": STATE["payload_bytes"], "gets": len(STATE["fetches"]),
            "result_bytes": len(raw), "result_sha256": sha256(raw).hexdigest(),
            "first_error": result["first_error"]}, sort_keys=True), flush=True)
        check_time(final_deadline)
        return 0 if result["passed"] else 1
    except BaseException as exc:
        try:
            inputs.metadata(inputs.DEPS / "FINALIZATION_FAILED.json",
                {"passed": False, "first_error": result["first_error"],
                 "late_error": {"type": type(exc).__name__, "message": str(exc)}})
        except BaseException:
            pass
        return 1
