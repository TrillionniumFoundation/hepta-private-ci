"""Resolve nine fixed original dependency wheels; no installation or scientific import."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

SOURCE = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-source-282018167c22-v1/source_review_v1")
OUTPUT = Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/metadata_v1")
BEGAN = time.monotonic()
OBS = dict(http_attempted=0, http_completed=0, returned_HTTP_bytes=0, input_reads=0,
           input_returned_bytes=0, input_reserved_bytes=0, cleanup_errors=[], events=[])
WRITTEN = set()


def need(value, name):
    if not value:
        raise ValueError(name)


def checkpoint(final=False):
    if time.monotonic() - BEGAN >= (170 if final else 150):
        raise TimeoutError("metadata_final_deadline" if final else "metadata_work_deadline")


def read_file(path, cap, pin=None):
    OBS["input_reads"] += 1
    OBS["input_reserved_bytes"] += cap + 1
    need(OBS["input_reads"] <= 160 and OBS["input_reserved_bytes"] <= 128 << 20,
         "finite_complete_input_read_reservations")
    stream, primary, raw = None, None, None
    try:
        need(path.resolve(strict=True) == path and not path.is_symlink(), "canonical_input")
        stream = path.open("rb")
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
             "bounded_single_link_input")
        raw = stream.read(cap + 1)
        OBS["input_returned_bytes"] += len(raw)
        after = os.fstat(stream.fileno())
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_nlink")
        need(len(raw) == before.st_size and all(getattr(before, k) == getattr(after, k) for k in keys),
             "complete_stable_input")
        actual = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        need(pin is None or actual == pin, "exact_input_pin")
    except BaseException as exc:
        primary = exc
    finally:
        if stream is not None:
            try:
                stream.close()
            except BaseException as exc:
                OBS["cleanup_errors"].append(dict(type=type(exc).__name__, message=str(exc)))
                if primary is None:
                    primary = exc
    if primary is not None:
        raise primary
    return raw


def save(name, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    need(len(raw) <= 2 << 20 and Path(name).name == name, "bounded_output_document")
    with (OUTPUT / name).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    WRITTEN.add(name)


def source_snapshot(manifest_hash):
    raw = read_file(SOURCE / "SOURCE_MANIFEST.json", 65536)
    need(hashlib.sha256(raw).hexdigest() == manifest_hash, "published_source_manifest")
    doc = json.loads(raw)
    need(doc["schema"] == "hepta.e96.physical-runtime-recovery-source.v1"
         and 1 <= len(doc["files"]) <= 32
         and sum(p["bytes"] for p in doc["files"].values()) <= 1 << 19, "source_manifest_schema")
    files = {}
    for name, pin in sorted(doc["files"].items()):
        checkpoint(final=True)
        need(Path(name).name == name and name not in (".", ".."), "flat_source_member")
        data = read_file(SOURCE / name, pin["bytes"], pin)
        files[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    return dict(manifest=dict(bytes=len(raw), sha256=manifest_hash), files=files)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, name):
    checkpoint()
    OBS["http_attempted"] += 1
    need(OBS["http_attempted"] <= 9 and Path(name).name == name, "nine_fixed_metadata_requests")
    event = dict(url=url, output=name, returned_bytes=0, complete=False, failure=None)
    OBS["events"].append(event)
    response, target, primary = None, None, None
    raw = bytearray()
    try:
        target = (OUTPUT / name).open("xb")
        WRITTEN.add(name)
        request = urllib.request.Request(url, headers={"Accept": "application/json", "Accept-Encoding": "identity"})
        response = urllib.request.build_opener(NoRedirect).open(request, timeout=20)
        event["status"] = response.status
        need(response.status == 200 and response.geturl() == url, "exact_no_redirect_HTTPS_response")
        need(response.headers.get("Content-Encoding", "identity") == "identity", "uncompressed_metadata")
        length = response.headers.get("Content-Length")
        need(length is None or (length.isdigit() and int(length) <= 1 << 20), "metadata_content_length")
        while True:
            checkpoint()
            chunk = response.read(min(65536, (1 << 20) - len(raw) + 1))
            if not chunk:
                break
            raw.extend(chunk)
            event["returned_bytes"] += len(chunk)
            OBS["returned_HTTP_bytes"] += len(chunk)
            target.write(chunk)
            need(len(raw) <= 1 << 20 and OBS["returned_HTTP_bytes"] <= 9 * ((1 << 20) + 1),
                 "metadata_returned_bytes_including_sentinel")
        checkpoint()
        target.flush()
        os.fsync(target.fileno())
        event.update(complete=True, sha256=hashlib.sha256(raw).hexdigest())
        OBS["http_completed"] += 1
    except BaseException as exc:
        primary = exc
        event["failure"] = dict(type=type(exc).__name__, message=str(exc))
    finally:
        for obj in (response, target):
            if obj is not None:
                try:
                    if obj is target:
                        target.flush()
                        os.fsync(target.fileno())
                    obj.close()
                except BaseException as exc:
                    OBS["cleanup_errors"].append(dict(type=type(exc).__name__, message=str(exc)))
                    if primary is None:
                        primary = exc
        if primary is not None:
            event["complete"] = False
    if primary is not None:
        raise primary
    return bytes(raw)


def inventory():
    names = {p.name for p in OUTPUT.iterdir()}
    need(names == WRITTEN and len(names) <= 32, "exact_owned_metadata_output_set")
    result = {}
    for name in sorted(names):
        need(not name.startswith(".hepta-"), "tool_control_is_not_business_output")
        size = (OUTPUT / name).lstat().st_size
        need(size <= 16 << 20, "one_owned_output_cap")
        data = read_file(OUTPUT / name, size)
        result[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    need(sum(v["bytes"] for v in result.values()) <= 16 << 20, "final_complete_16MiB_output")
    return result


def main():
    result = dict(schema="hepta.e96.runtime-dependency-resolution.v1", passed=False,
                  first_error=None, cleanup_errors=[], resolved=[], installation_calls=0,
                  model_calls=0, AD_calls=0, LP_calls=0, source_before=None, source_after=None)
    made = False
    try:
        need(len(sys.argv) == 2 and re.fullmatch("[0-9a-f]{64}", sys.argv[1]) is not None,
             "one_actual_source_manifest_sha")
        need(__debug__ and sys.flags.isolated == 1 and sys.flags.no_site == 1
             and sys.flags.dont_write_bytecode == 1 and sys.executable == "/usr/bin/python3.14",
             "explicit_system_stdlib_metadata_interpreter")
        need(SOURCE.resolve(strict=True) == SOURCE, "canonical_source")
        OUTPUT.parent.mkdir(exist_ok=True)
        need(OUTPUT.parent.resolve(strict=True) == OUTPUT.parent, "canonical_new_owned_parent")
        OUTPUT.mkdir(exist_ok=False)
        made = True
        result["source_before"] = source_snapshot(sys.argv[1])
        plan = json.loads(read_file(SOURCE / "ARTIFACT_PLAN.json", 65536))
        need(plan["schema"] == "hepta.e96.physical-runtime-recovery-artifact-plan.v1"
             and plan["owned_root"] == str(OUTPUT.parent) and len(plan["dependencies"]) == 9,
             "fixed_dependency_plan")
        pin = plan["interpreter"]
        read_file(Path(pin["path"]), pin["bytes"], {k: pin[k] for k in ("bytes", "sha256")})
        for i, wanted in enumerate(plan["dependencies"]):
            url = "https://pypi.org/pypi/" + wanted["name"] + "/" + wanted["version"] + "/json"
            need(url == wanted["metadata_url"], "fixed_version_metadata_endpoint")
            raw = fetch(url, "P" + str(i) + ".json")
            doc = json.loads(raw)
            need(doc["info"]["name"].replace("_", "-").lower() == wanted["name"].lower()
                 and doc["info"]["version"] == wanted["version"], "exact_distribution_version")
            rows = [v for v in doc["urls"] if v["filename"] == wanted["filename"]]
            need(len(rows) == 1, "one_predeclared_wheel_filename")
            wheel = rows[0]
            parsed = urllib.parse.urlsplit(wheel["url"])
            need(wheel["packagetype"] == "bdist_wheel" and wheel["yanked"] is False
                 and parsed.scheme == "https" and parsed.netloc == "files.pythonhosted.org"
                 and not parsed.query and not parsed.fragment
                 and urllib.parse.unquote(parsed.path.rsplit("/", 1)[-1]) == wanted["filename"],
                 "fixed_wheel_origin_and_type")
            digest, size = wheel["digests"]["sha256"], wheel["size"]
            need(type(size) is int and 0 < size <= 16 << 20
                 and type(digest) is str and re.fullmatch("[0-9a-f]{64}", digest), "wheel_hash_size")
            result["resolved"].append(dict(name=wanted["name"], version=wanted["version"],
                filename=wanted["filename"], url=wheel["url"], bytes=size, sha256=digest,
                requires_python=wheel.get("requires_python"), requires_dist=doc["info"].get("requires_dist"),
                metadata=dict(file="P"+str(i)+".json", bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())))
        need(sum(x["bytes"] for x in result["resolved"]) <= 32 << 20, "dependency_archive_total_32MiB")
        checkpoint()
        save("DEPENDENCY_LOCK.json", dict(schema="hepta.e96.runtime-fixed-wheel-lock.v1",
             install_authorized=False, wheels=result["resolved"]))
        result["passed"] = True
    except BaseException as exc:
        result["first_error"] = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
    finally:
        if made:
            try:
                result["source_after"] = source_snapshot(sys.argv[1])
                need(result["source_before"] == result["source_after"], "unchanged_source")
                checkpoint(final=True)
            except BaseException as exc:
                problem = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
                if result["first_error"] is None:
                    result["first_error"] = problem
                else:
                    result["cleanup_errors"].append(problem)
                result["passed"] = False
            result.update(observed=OBS, wall_before_result_seconds=time.monotonic()-BEGAN,
                          IO_scope="OBS in RESULT ends before RESULT/MANIFEST serialization and final inventory; stdout gives later read totals.",
                          module_files={k: str(getattr(v, "__file__", "")) for k, v in sorted(sys.modules.items())})
            try:
                save("RESULT.json", result)
                save("MANIFEST.json", inventory())
                inventory()
                checkpoint(final=True)
            except BaseException as exc:
                problem = dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc())
                if result["first_error"] is None:
                    result["first_error"] = problem
                else:
                    result["cleanup_errors"].append(problem)
                result["passed"] = False
                try:
                    save("FINALIZATION_FAILED.json", dict(first_error=result["first_error"],
                         cleanup_errors=result["cleanup_errors"], observed=OBS))
                except BaseException:
                    pass
        print(json.dumps(dict(passed=result["passed"], metadata_completed=OBS["http_completed"],
              first_error=result["first_error"], output=str(OUTPUT),
              read_totals_through_final_inventory={k:OBS[k] for k in
                  ("input_reads","input_reserved_bytes","input_returned_bytes")})), flush=True)
        checkpoint(final=True)
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
