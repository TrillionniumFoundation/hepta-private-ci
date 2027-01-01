"""Fixed 52-object supply; pinned packaging parses dependency metadata, no model execution."""
import argparse
import collections
import email.policy
import email.parser
import encodings.cp437
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import ssl
import stat
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

SCHEMA = "pft.indexed152.environment-worker.v1"
ROOT_NAME = "pft971240-indexed152-exact-env-v1"
SOURCE = Path(__file__).resolve().parent
CHUNK = 65536
TOTAL_BYTES = 306218450
BODY_CAP = 320 << 20
RESULT_CAP = 1 << 20
STAGE = None
DEADLINE = None
REQUIREMENT = None
INVALID_REQUIREMENT = None
PARSE_TAG = None
RESULT = {"schema": SCHEMA, "completed": False, "errors": [], "cleanup_errors": [],
          "io": {}, "objects": [], "http_open_attempted": 0, "http_body_bytes_returned": 0,
          "body_get_attempts": 0, "redirect_hops": 0, "large_file_content_executed": False,
          "model_loads": 0, "model_forwards": 0, "array_decodes": 0, "installations": 0}

class SupplyFailure(Exception):
    pass

def need(condition, code):
    if not condition:
        raise SupplyFailure(code)

def tick():
    need(DEADLINE is not None and time.monotonic() < DEADLINE, "WORKER_DEADLINE")

def bump(name, amount=1):
    RESULT["io"][name] = RESULT["io"].get(name, 0) + amount

def failure(stage, error):
    item = {"stage": stage, "type": type(error).__name__}
    if isinstance(error, SupplyFailure):
        item["code"] = str(error)
    if isinstance(error, OSError) and isinstance(error.errno, int):
        item["errno"] = error.errno
    if isinstance(error, urllib.error.HTTPError):
        item["http_status"] = error.code
    RESULT["errors"].append(item)

def canonical(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=True, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("ascii")

def parse(data):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "DUPLICATE_JSON_KEY")
            out[k] = v
        return out
    return json.loads(data.decode("utf-8"), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(SupplyFailure("NONFINITE_JSON")))

def read_file(path, cap, expected=None):
    tick()
    bump("read_open_attempted")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump("read_open_returned")
    parts, total = [], 0
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size <= cap, "READ_FILE_TYPE_SIZE")
        while True:
            tick()
            bump("read_attempted")
            data = os.read(fd, min(CHUNK, cap - total + 1))
            bump("read_returned")
            bump("bytes_read_returned", len(data))
            if not data:
                break
            total += len(data)
            need(total <= cap, "READ_CAP")
            parts.append(data)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "READ_CHANGED")
        data = b"".join(parts)
        need(len(data) == before.st_size, "SHORT_READ")
        pin = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if expected is not None:
            need(pin == expected, "READ_PIN")
        bump("read_validated")
        return data, pin
    finally:
        os.close(fd)
        bump("read_close_returned")

def hash_file(path, expected):
    tick()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    bump("hash_open_returned")
    digest, total = hashlib.sha256(), 0
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_size == expected["bytes"], "HASH_SIZE_TYPE")
        while True:
            tick()
            bump("hash_read_attempted")
            data = os.read(fd, CHUNK)
            bump("hash_read_returned")
            bump("hash_bytes_returned", len(data))
            if not data:
                break
            total += len(data)
            need(total <= expected["bytes"], "HASH_OVERSIZE")
            digest.update(data)
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "HASH_CHANGED")
        pin = {"bytes": total, "sha256": digest.hexdigest()}
        need(pin == expected, "HASH_PIN")
        bump("hash_validated")
        return pin
    finally:
        os.close(fd)
        bump("hash_close_returned")

def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
        bump("directory_fsync_returned")
    finally:
        os.close(fd)

def write_new(path, data, cap):
    need(len(data) <= cap, "WRITE_CAP")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    bump("write_open_returned")
    done = 0
    try:
        while done < len(data):
            bump("write_attempted")
            n = os.write(fd, memoryview(data)[done:done + CHUNK])
            bump("write_returned")
            bump("bytes_written_returned", n)
            need(n > 0, "SHORT_WRITE")
            done += n
        os.fsync(fd)
        bump("file_fsync_returned")
    finally:
        os.close(fd)
        bump("write_close_returned")
    fsync_dir(path.parent)
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def safe_relative(name, prefix=None):
    need(isinstance(name, str) and 0 < len(name.encode("utf-8")) <= 1024 and
         "\x00" not in name and "\\" not in name, "ARCHIVE_PATH")
    stripped = name[:-1] if name.endswith("/") else name
    bits = stripped.split("/")
    need(all(x not in ("", ".", "..") for x in bits), "ARCHIVE_COMPONENT")
    need(not PurePosixPath(stripped).is_absolute(), "ARCHIVE_ABSOLUTE")
    if prefix is not None:
        need(bits[0] == prefix, "SOURCE_PREFIX")
    return stripped

def expected_objects(lock):
    need(lock["target"]["python"] == "3.13.18" and lock["target"]["architecture"] == "x86_64",
         "LOCK_TARGET")
    need(lock["wheel_count"] == len(lock["wheels"]) == 39 and
         lock["asset_count"] == len(lock["assets"]) == 4, "LOCK_ROSTER")
    objects = []
    for wheel in lock["wheels"]:
        objects.append({"id": "wheel:" + wheel["name"], "kind": "wheel",
                        "relative": "wheelhouse/" + wheel["filename"],
                        "url": wheel["url"], "bytes": wheel["bytes"], "sha256": wheel["sha256"],
                        "maximum_redirects": 0})
    src = lock["python_source"]
    objects.append({"id": "python_source", "kind": "source",
                    "relative": "downloads/" + src["filename"], "url": src["url"],
                    "bytes": src["bytes"], "sha256": src["sha256"], "maximum_redirects": 0})
    for asset in lock["assets"]:
        objects.append({"id": "asset:" + asset["name"], "kind": "asset",
                        "relative": "assets/" + asset["name"], "url": asset["url"],
                        "bytes": asset["bytes"], "sha256": asset["sha256"],
                        "maximum_redirects": asset["maximum_redirects"]})
    need(len(objects) == 44 and sum(x["bytes"] for x in objects) == TOTAL_BYTES, "LOCK_TOTAL")
    need(len({x["id"] for x in objects}) == 44 and
         len({x["relative"] for x in objects}) == 44, "LOCK_UNIQUENESS")
    for obj in objects:
        safe_relative(obj["relative"])
        need(type(obj["bytes"]) is int and 0 < obj["bytes"] <= 200 << 20 and
             re.fullmatch("[0-9a-f]{64}", obj["sha256"]) is not None, "OBJECT_PIN")
    first = next(x for x in objects if x["id"] == "wheel:transformers")
    return [first] + [x for x in objects if x is not first]

def allowed_url(url, model):
    p = urllib.parse.urlsplit(url)
    h = p.hostname or ""
    need(p.scheme == "https" and p.port in (None, 443) and p.username is None and
         p.password is None and not p.fragment and h.isascii() and len(h) <= 253, "HTTPS_ONLY")
    if model:
        need(h in ("huggingface.co", "hf.co") or h.endswith(".huggingface.co") or
             h.endswith(".hf.co"), "HF_REDIRECT_HOST")
    else:
        need(h in ("www.python.org", "files.pythonhosted.org", "download-r2.pytorch.org",
                   "raw.githubusercontent.com") and not p.query, "FIXED_ORIGIN")
    return p

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def fetch_one(root, obj, opener):
    tick()
    rec = {"id": obj["id"], "relative": obj["relative"], "expected_bytes": obj["bytes"],
           "expected_sha256": obj["sha256"], "status": "attempted", "redirects": [],
           "body_returned": 0, "written_returned": 0, "fsynced": False, "promoted": False}
    RESULT["objects"].append(rec)
    target, partial = root / obj["relative"], root / (obj["relative"] + ".part")
    need(not target.exists() and not target.is_symlink(), "TARGET_EXISTS")
    fd = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    response = None
    written_digest = hashlib.sha256()
    RESULT["body_get_attempts"] += 1
    need(RESULT["body_get_attempts"] <= 44, "GET_CAP")
    try:
        url = obj["url"]
        model = obj["id"] in ("asset:config.json", "asset:tokenizer.json", "asset:tokenizer_config.json", "asset:model.safetensors")
        for number in range(obj["maximum_redirects"] + 1):
            tick()
            allowed_url(url, model)
            RESULT["http_open_attempted"] += 1
            need(RESULT["http_open_attempted"] <= 60, "HTTP_OPEN_CAP")
            request = urllib.request.Request(url, method="GET",
                      headers={"Accept": "application/octet-stream", "Accept-Encoding": "identity",
                               "User-Agent": "PFT-exact-environment-v1"})
            try:
                response = opener.open(request, timeout=min(20.0, max(0.01, DEADLINE-time.monotonic())))
            except urllib.error.HTTPError as ex:
                try:
                    rec["last_http_status"] = ex.code
                    need(model and number < 4 and ex.code in (301, 302, 303, 307, 308),
                         "HTTP_STATUS_OR_REDIRECT")
                    locations = ex.headers.get_all("Location", [])
                    need(len(locations) == 1 and 0 < len(locations[0]) <= 4096, "REDIRECT_LOCATION")
                    url = urllib.parse.urljoin(url, locations[0])
                    u = allowed_url(url, True)
                    RESULT["redirect_hops"] += 1
                    need(RESULT["redirect_hops"] <= 16, "REDIRECT_CAP")
                    rec["redirects"].append({"status": ex.code, "host": u.hostname,
                            "path_sha256": hashlib.sha256(u.path.encode()).hexdigest(),
                            "query_recorded": False})
                finally:
                    ex.close()
            else:
                break
        need(response is not None, "NO_RESPONSE")
        rec["last_http_status"] = response.status
        rec["final_host"] = allowed_url(response.geturl(), model).hostname
        need(response.status == 200 and
             response.headers.get("Content-Encoding", "identity").lower() == "identity",
             "HTTP_RESPONSE")
        lengths = response.headers.get_all("Content-Length", [])
        need(not lengths or (len(lengths) == 1 and lengths[0].isdecimal() and
             int(lengths[0]) == obj["bytes"]), "HTTP_LENGTH")
        while True:
            tick()
            bump("http_read_attempted")
            data = response.read(min(CHUNK, obj["bytes"] - rec["body_returned"] + 1))
            bump("http_read_returned")
            rec["body_returned"] += len(data)
            RESULT["http_body_bytes_returned"] += len(data)
            need(RESULT["http_body_bytes_returned"] <= BODY_CAP, "TOTAL_BODY_CAP")
            need(rec["body_returned"] <= obj["bytes"], "OBJECT_BODY_CAP")
            if not data:
                break
            done = 0
            while done < len(data):
                bump("download_write_attempted")
                n = os.write(fd, memoryview(data)[done:])
                bump("download_write_returned")
                need(n > 0, "DOWNLOAD_SHORT_WRITE")
                rec["written_returned"] += n
                written_digest.update(data[done:done+n])
                done += n
        need(rec["body_returned"] == rec["written_returned"] == obj["bytes"] and
             written_digest.hexdigest() == obj["sha256"], "DOWNLOAD_PIN")
        os.fsync(fd)
        rec["fsynced"] = True
    finally:
        rec["written_prefix_sha256"] = written_digest.hexdigest()
        if response is not None:
            try:
                response.close()
            except BaseException as ex:
                RESULT["cleanup_errors"].append({"stage": "http_close", "type": type(ex).__name__})
        try:
            os.close(fd)
        except BaseException as ex:
            RESULT["cleanup_errors"].append({"stage": "download_close", "type": type(ex).__name__})
    need(not RESULT["cleanup_errors"], "DOWNLOAD_CLOSE_FAILED")
    os.link(partial, target, follow_symlinks=False)
    rec["promoted"] = True
    fsync_dir(target.parent)
    os.unlink(partial)
    fsync_dir(target.parent)
    rec["status"] = "verified"
    return rec

def class_pins(lock, root, wheel):
    expected = {
        "transformers/models/gpt_neox/configuration_gpt_neox.py":
          "96d4f38cdbf4ecfcde2efe4b9268fac045cf47172e5f9166db55e99cef064ba2",
        "transformers/models/gpt_neox/modeling_gpt_neox.py":
          "9368cb5bdcbc5703193a1e7c5ac0aa22ea6d167878ad8e09c31f185e668fe6ae",
        "transformers/models/gpt_neox/tokenization_gpt_neox.py":
          "549558bec945935b4c7e0938d52ad7485eec072c825a65697b5d8c44613a3c52"}
    need(set(expected.values()) == set(lock["original_software_lock"]
         ["official_class_source_sha256"].values()), "ORIGINAL_CLASS_PINS")
    rows = []
    with zipfile.ZipFile(root / wheel["relative"], "r") as archive:
        infos = archive.infolist()
        need(len(infos) <= 100000 and len({i.filename for i in infos}) == len(infos),
             "EARLY_ZIP_ROSTER")
        for name, digest in expected.items():
            tick()
            info = archive.getinfo(name)
            need(info.file_size <= 8 << 20 and not info.flag_bits & 1, "CLASS_MEMBER")
            data = archive.read(info)
            bump("class_source_bytes_returned", len(data))
            actual = hashlib.sha256(data).hexdigest()
            rows.append({"member": name, "bytes": len(data), "sha256": actual,
                         "expected_sha256": digest, "matches": actual == digest})
            RESULT["class_source_checks"] = rows
            need(actual == digest, "ORIGINAL_CLASS_SOURCE_MISMATCH")
    return rows

def acquire(root, lock, objects):
    for name in ("downloads", "wheelhouse", "assets"):
        (root / name).mkdir(mode=0o700, exist_ok=False)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(),
               urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    for index, obj in enumerate(objects):
        fetch_one(root, obj, opener)
        if index == 0:
            need(obj["id"] == "wheel:transformers", "EARLY_CLASS_ORDER")
            class_pins(lock, root, obj)
            RESULT["early_original_class_gate_passed"] = True
    need(len(RESULT["objects"]) == 44 and RESULT["http_body_bytes_returned"] == TOTAL_BYTES and
         all(x["status"] == "verified" for x in RESULT["objects"]), "ACQUISITION_TOTAL")
    manifest = {"schema": "pft.rankone.acquired-objects.v1",
                "objects": [{"id": o["id"], "relative": o["relative"], "bytes": o["bytes"],
                            "sha256": o["sha256"]} for o in objects],
                "early_original_class_gate_passed": True}
    RESULT["acquisition_manifest"] = write_new(root / "ACQUISITION_MANIFEST.json",
                                               canonical(manifest), 262144)

def archive_member(info):
    name = safe_relative(info.filename)
    mode = info.external_attr >> 16
    kind = stat.S_IFMT(mode)
    need(kind in (0, stat.S_IFREG, stat.S_IFDIR) and not info.flag_bits & 1,
         "WHEEL_MEMBER_TYPE")
    need(info.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), "WHEEL_COMPRESSION")
    need(0 <= info.file_size <= 1 << 30 and 0 <= info.compress_size <= 200 << 20,
         "WHEEL_MEMBER_SIZE")
    return name

def norm_name(value):
    return re.sub("[-_.]+", "-", value).lower()

def requirement_counter(values):
    need(REQUIREMENT is not None and len(values) <= 2048, "REQUIREMENT_PARSER_NOT_READY")
    need(all(type(value) is str and len(value) <= 8192 for value in values),
         "REQUIREMENT_TEXT_CAP")
    try:
        return collections.Counter(REQUIREMENT(value) for value in values)
    except INVALID_REQUIREMENT:
        raise SupplyFailure("WHEEL_DEPENDENCY_PARSE") from None


def requirement_parser_origins(wheel_path):
    rows = []
    for name, module in sorted(sys.modules.items()):
        if name == "packaging" or name.startswith("packaging."):
            origin = getattr(module, "__file__", None)
            archive = getattr(getattr(module, "__loader__", None), "archive", None)
            need(type(origin) is str and origin.startswith(str(wheel_path) + "/packaging/")
                 and archive == str(wheel_path), "REQUIREMENT_PARSER_MODULE_ORIGIN")
            rows.append({"name": name, "origin": origin})
    need(0 < len(rows) <= 32, "REQUIREMENT_PARSER_MODULE_COUNT")
    return rows


def load_requirement_parser(root, lock):
    global REQUIREMENT, INVALID_REQUIREMENT, PARSE_TAG
    need(REQUIREMENT is None and not any(
        name == "packaging" or name.startswith("packaging.") for name in sys.modules),
        "REQUIREMENT_PARSER_ALREADY_LOADED")
    matches = [wheel for wheel in lock["wheels"] if wheel["name"] == "packaging"]
    need(len(matches) == 1, "REQUIREMENT_PARSER_LOCK")
    wheel = matches[0]
    need(wheel["version"] == "25.0" and wheel["filename"] == "packaging-25.0-py3-none-any.whl"
         and wheel["bytes"] == 66469 and wheel["sha256"] ==
         "29572ef2b1f17581046b3a2227d5c611fb25ec70ca1ba8554b24b0e69331a484",
         "REQUIREMENT_PARSER_PIN")
    path = root / "wheelhouse" / wheel["filename"]
    before = hash_file(path, {"bytes": wheel["bytes"], "sha256": wheel["sha256"]})
    with zipfile.ZipFile(path, "r") as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 128, "REQUIREMENT_PARSER_ARCHIVE_CAP")
        names = [archive_member(info) for info in infos]
        need(len(set(names)) == len(names) and sum(info.file_size for info in infos) <= 1 << 20,
             "REQUIREMENT_PARSER_ARCHIVE_SHAPE")
    original_path = list(sys.path)
    RESULT["large_file_content_executed"] = True
    RESULT["artifact_python_execution_scope"] = "hash-pinned packaging 25.0 dependency and compatibility-tag parsers only"
    try:
        sys.path.insert(0, str(path))
        module = __import__("packaging.requirements", fromlist=["Requirement", "InvalidRequirement"])
        package = sys.modules["packaging"]
        need(package.__version__ == "25.0", "REQUIREMENT_PARSER_VERSION")
        REQUIREMENT, INVALID_REQUIREMENT = module.Requirement, module.InvalidRequirement
        tag_module = __import__("packaging.tags", fromlist=["parse_tag"])
        PARSE_TAG = tag_module.parse_tag
    finally:
        sys.path[:] = original_path
    RESULT["requirement_parser"] = {"version": "25.0", "wheel_before": before,
        "module_origins": requirement_parser_origins(path),
        "marker_evaluation_calls": 0, "installation_calls": 0, "network_calls": 0}
    cases = [
        ("quote_style", ["typing-extensions>=4.0.0; python_version < '3.9'"],
         ['typing-extensions>=4.0.0; python_version < "3.9"'], True),
        ("outside_whitespace", ["thing >= 2 ; os_name == 'posix'"],
         ["thing>=2;os_name=='posix'"], True),
        ("version_parentheses_and_order", ["thing (>=2,<3)"], ["thing<3,>=2"], True),
        ("name_case_and_extra_order", ["Thing[z,a]>=1"], ["thing[a,z]>=1"], True),
        ("changed_version", ["thing>=2"], ["thing>=3"], False),
        ("changed_marker_operator", ["thing;python_version<'3.9'"],
         ["thing;python_version<='3.9'"], False),
        ("marker_literal_whitespace_preserved", ["thing;os_name=='a b'"],
         ["thing;os_name=='ab'"], False),
        ("boolean_operator_preserved", ["thing;os_name=='a' and sys_platform=='b'"],
         ["thing;os_name=='a' or sys_platform=='b'"], False),
        ("missing_dependency", ["first", "second"], ["first"], False),
        ("duplicate_multiplicity", ["first", "first"], ["first"], False),
    ]
    controls = []
    RESULT["requirement_parser_controls"] = controls
    for name, left, right, expected in cases:
        equal = requirement_counter(left) == requirement_counter(right)
        controls.append({"name": name, "left": left, "right": right,
                         "expected_equal": expected, "observed_equal": equal,
                         "passed": equal is expected})
        need(equal is expected, "REQUIREMENT_PARSER_CONTROL")
    for name, raw in [("invalid_operator", "thing=>1"),
                      ("unknown_marker", "thing;not_a_marker=='x'")]:
        rejected = False
        try:
            REQUIREMENT(raw)
        except INVALID_REQUIREMENT:
            rejected = True
        controls.append({"name": name, "raw": raw, "rejected": rejected, "passed": rejected})
        need(rejected, "REQUIREMENT_PARSER_INVALID_CONTROL")
    RESULT["requirement_parser_controls_passed"] = len(controls) == 12 and all(
        item["passed"] for item in controls)
    run_tag_controls()
    return path


def expanded_tags(raw_values):
    """Compare complete finite tag sets, without host filtering or alias removal."""
    need(PARSE_TAG is not None and type(raw_values) is list
         and 1 <= len(raw_values) <= 32, "TAG_LIST_BOUND")
    expanded = set()
    for value in raw_values:
        need(type(value) is str and len(value) <= 512, "TAG_TEXT_BOUND")
        value = value.strip()
        fields = value.split("-")
        need(len(fields) == 3, "TAG_TRIPLE")
        components = [field.split(".") for field in fields]
        need(all(1 <= len(part) <= 8 and all(
            re.fullmatch(r"[a-z0-9_]{1,64}", word) is not None for word in part)
            for part in components), "TAG_COMPONENT")
        count = len(components[0]) * len(components[1]) * len(components[2])
        need(count <= 64, "TAG_EXPANSION_BOUND")
        expanded.update(PARSE_TAG(value))
        bump("tag_parse_calls")
        need(len(expanded) <= 256, "TAG_UNION_BOUND")
    return expanded


def run_tag_controls():
    cases = [
        ("single", ["py3-none-any"], ["py3-none-any"], True),
        ("python_compression", ["py2.py3-none-any"],
         ["py2-none-any", "py3-none-any"], True),
        ("observed_pydantic_platform_compression",
         ["cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64"],
         ["cp313-cp313-manylinux2014_x86_64", "cp313-cp313-manylinux_2_17_x86_64"], True),
        ("three_axis_cartesian_set", ["py2.py3-abi3.none-linux_x86_64.any"],
         ["py2-abi3-linux_x86_64", "py2-abi3-any", "py2-none-linux_x86_64", "py2-none-any",
          "py3-abi3-linux_x86_64", "py3-abi3-any", "py3-none-linux_x86_64", "py3-none-any"], True),
        ("changed_interpreter", ["cp313-cp313-linux_x86_64"],
         ["cp314-cp313-linux_x86_64"], False),
        ("changed_abi", ["cp313-cp313-linux_x86_64"],
         ["cp313-abi3-linux_x86_64"], False),
        ("changed_architecture", ["cp313-cp313-linux_x86_64"],
         ["cp313-cp313-linux_aarch64"], False),
        ("missing_platform_member", ["cp313-cp313-manylinux_2_17_x86_64.manylinux2014_x86_64"],
         ["cp313-cp313-manylinux_2_17_x86_64"], False),
    ]
    records = RESULT["tag_parser_controls"] = []
    for name, left, right, expected in cases:
        observed = expanded_tags(left) == expanded_tags(right)
        records.append({"name": name, "left": left, "right": right,
                        "expected_equal": expected, "observed_equal": observed,
                        "passed": observed is expected})
        need(observed is expected, "TAG_PARSER_CONTROL")
    for name, raw, code in [
        ("missing_axis", "py3-none", "TAG_TRIPLE"),
        ("empty_axis", "py3--any", "TAG_COMPONENT"),
        ("invalid_component", "py3-none-any;os_name", "TAG_COMPONENT"),
        ("bounded_cartesian_expansion", "p1.p2.p3.p4.p5-a1.a2.a3.a4.a5-x.y.z", "TAG_EXPANSION_BOUND"),
    ]:
        rejected = False
        try:
            expanded_tags([raw])
        except SupplyFailure as error:
            rejected = str(error) == code
        records.append({"name": name, "raw": raw, "expected_rejection": code,
                        "rejected": rejected, "passed": rejected})
        need(rejected, "TAG_PARSER_INVALID_CONTROL")
    RESULT["tag_parser_controls_passed"] = len(records) == 12 and all(x["passed"] for x in records)


def root_metadata_member(infos, record):
    """Select the distribution root, preserving nested vendor metadata as payload."""
    metadata = [i for i in infos if i.filename.endswith(".dist-info/METADATA")]
    need(len(metadata) <= 256, "WHEEL_METADATA_PATH_CAP")
    roots = [i for i in metadata if i.filename.count("/") == 1 and
             len(i.filename.split("/", 1)[0]) > len(".dist-info")]
    record.update(all_dist_info_metadata_paths=[i.filename for i in metadata],
                  root_dist_info_metadata_paths=[i.filename for i in roots],
                  nested_dist_info_metadata_count=len(metadata) - len(roots),
                  metadata_path_inventory_complete=True)
    need(len(roots) == 1, "WHEEL_METADATA_ROSTER")
    need(0 < roots[0].file_size <= 1 << 20, "WHEEL_METADATA_CAP")
    record["selected_metadata_path"] = roots[0].filename
    return roots[0]


def run_metadata_roster_controls():
    def member(name, size=17):
        info = zipfile.ZipInfo(name)
        info.file_size = size
        return info
    primary = "sample-1.0.dist-info/METADATA"
    nested = "sample/_vendor/vendor-2.0.dist-info/METADATA"
    cases = [
        ("one_distribution_root", [(primary, 17)], primary, None),
        ("root_plus_nested_vendor", [(primary, 17), (nested, 19)], primary, None),
        ("nested_is_not_distribution_root", [(nested, 19)], None, "WHEEL_METADATA_ROSTER"),
        ("two_distribution_roots", [(primary, 17), ("other-1.0.dist-info/METADATA", 17)],
         None, "WHEEL_METADATA_ROSTER"),
        ("missing_metadata", [], None, "WHEEL_METADATA_ROSTER"),
        ("wheel_is_not_metadata", [("sample-1.0.dist-info/WHEEL", 17)], None, "WHEEL_METADATA_ROSTER"),
        ("metadata_size_bound", [(primary, (1 << 20) + 1)], None, "WHEEL_METADATA_CAP"),
        ("empty_distribution_name", [(".dist-info/METADATA", 17)], None, "WHEEL_METADATA_ROSTER"),
    ]
    records = RESULT["metadata_roster_controls"] = []
    for name, fixture, expected, error_code in cases:
        record = {"name": name, "expected_selected": expected, "expected_rejection": error_code}
        try:
            found = root_metadata_member([member(path, size) for path, size in fixture], record)
            record["observed_selected"] = found.filename
            record["passed"] = error_code is None and found.filename == expected
        except SupplyFailure as error:
            record["observed_rejection"] = str(error)
            record["passed"] = error_code is not None and str(error) == error_code
        records.append(record)
        need(record["passed"], "METADATA_ROSTER_CONTROL")
    RESULT["metadata_roster_controls_passed"] = len(records) == 8 and all(r["passed"] for r in records)


def inspect_wheel(root, wheel):
    tick()
    record = {"name": wheel["name"], "version": wheel["version"], "validated": False}
    RESULT.setdefault("wheel_checks", []).append(record)
    with zipfile.ZipFile(root / "wheelhouse" / wheel["filename"], "r") as archive:
        infos = archive.infolist()
        need(0 < len(infos) <= 100000, "WHEEL_MEMBER_COUNT")
        names = [archive_member(info) for info in infos]
        need(len(set(names)) == len(names), "WHEEL_DUPLICATE_PATH")
        RESULT["wheel_member_count"] = RESULT.get("wheel_member_count", 0) + len(infos)
        RESULT["wheel_uncompressed_bytes"] = RESULT.get("wheel_uncompressed_bytes", 0) + sum(
            info.file_size for info in infos)
        need(RESULT["wheel_member_count"] <= 100000 and
             RESULT["wheel_uncompressed_bytes"] <= 2 << 30, "WHEEL_AGGREGATE_CAP")
        metadata_info = root_metadata_member(infos, record)
        metadata = archive.read(metadata_info)
        bump("wheel_metadata_bytes_returned", len(metadata))
        msg = email.parser.BytesParser(policy=email.policy.default).parsebytes(metadata)
        need(not msg.defects, "METADATA_PARSE_DEFECT")
        need(norm_name(str(msg["Name"])) == wheel["name"] and
             str(msg["Version"]) == wheel["version"], "WHEEL_NAME_VERSION")
        need((str(msg["Requires-Python"]) if msg["Requires-Python"] is not None else "") ==
             (wheel["requires_python"] or ""), "WHEEL_REQUIRES_PYTHON")
        requires = [str(x) for x in msg.get_all("Requires-Dist", [])]
        expected = list(wheel["requires_dist"])
        record.update(requires_dist_original=requires, requires_dist_lock_original=expected,
                      metadata_bytes=len(metadata), metadata_sha256=hashlib.sha256(metadata).hexdigest())
        actual_counter, expected_counter = requirement_counter(requires), requirement_counter(expected)
        record.update(requires_dist_parsed=[str(REQUIREMENT(x)) for x in requires],
                      requires_dist_lock_parsed=[str(REQUIREMENT(x)) for x in expected])
        need(actual_counter == expected_counter, "WHEEL_DEPENDENCY_DECLARATION")
        wheel_name = metadata_info.filename.rsplit("/", 1)[0] + "/WHEEL"
        wheel_info = archive.getinfo(wheel_name)
        need(wheel_info.file_size <= 65536, "WHEEL_TAG_METADATA_CAP")
        wheel_bytes = archive.read(wheel_info)
        bump("wheel_tag_bytes_returned", len(wheel_bytes))
        wm = email.parser.BytesParser(policy=email.policy.default).parsebytes(wheel_bytes)
        need(not wm.defects, "WHEEL_TAG_PARSE_DEFECT")
        fields = wheel["filename"][:-4].rsplit("-", 3)
        need(len(fields) == 4, "WHEEL_FILENAME_TAGS")
        raw_tags = [str(x) for x in wm.get_all("Tag", [])]
        record.update(wheel_metadata_bytes=len(wheel_bytes),
                      wheel_metadata_sha256=hashlib.sha256(wheel_bytes).hexdigest(),
                      wheel_metadata_utf8=wheel_bytes.decode("utf-8"),
                      tags_original=raw_tags, filename_tags_original="-".join(fields[1:]))
        wanted = expanded_tags(["-".join(fields[1:])])
        actual = expanded_tags(raw_tags)
        record.update(filename_tags_expanded=sorted(str(x) for x in wanted),
                      metadata_tags_expanded=sorted(str(x) for x in actual))
        need(wanted == actual, "WHEEL_TAGS")
        record.update(validated=True, member_count=len(infos),
                      uncompressed_bytes=sum(x.file_size for x in infos),
                      metadata_bytes=len(metadata), metadata_sha256=hashlib.sha256(metadata).hexdigest(),
                      wheel_metadata_sha256=hashlib.sha256(wheel_bytes).hexdigest(),
                      requires_dist_count=len(requires), tags=sorted(str(x) for x in actual),
                      member_crc_scope="ZIP reader verified CRC for METADATA/WHEEL; whole wheel SHA is separately exact.")
    return record

def ensure_directory(base, parts):
    here = base
    for part in parts:
        here = here / part
        try:
            os.mkdir(here, 0o700)
            bump("source_directory_created")
        except FileExistsError:
            st = os.lstat(here)
            need(stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode),
                 "SOURCE_PARENT_TYPE")
    return here

def extract_python(root, source_pin):
    archive_path = root / "downloads" / source_pin["filename"]
    prefix = "Python-3.13.18"
    members, names, total = [], set(), 0
    with tarfile.open(archive_path, "r:xz") as archive:
        for member in archive:
            tick()
            name = safe_relative(member.name, prefix)
            need(name not in names, "TAR_DUPLICATE")
            names.add(name)
            need(member.isfile() or member.isdir(), "TAR_MEMBER_TYPE")
            need(not member.mode & 0o6000, "TAR_PRIVILEGED_MODE")
            need(0 <= member.size <= 1 << 30, "TAR_MEMBER_SIZE")
            total += member.size
            need(len(members) < 20000 and total <= 512 << 20, "TAR_AGGREGATE_CAP")
            members.append({"path": name, "bytes": member.size, "is_dir": member.isdir(),
                            "executable": bool(member.mode & 0o111)})
    RESULT["tar_scan"] = {"member_count": len(members), "uncompressed_bytes": total,
                          "complete": True, "links": 0}
    destination = root / "source"
    destination.mkdir(mode=0o700, exist_ok=False)
    extracted = []
    RESULT["source_extract_inventory_complete"] = False
    with tarfile.open(archive_path, "r:xz") as archive:
        iterator = iter(archive)
        for expected in members:
            tick()
            member = next(iterator)
            name = safe_relative(member.name, prefix)
            need(name == expected["path"] and member.size == expected["bytes"] and
                 member.isdir() == expected["is_dir"], "TAR_SECOND_PASS_IDENTITY")
            parts = name.split("/")
            if member.isdir():
                ensure_directory(destination, parts)
                extracted.append({"path": name, "kind": "directory"})
                continue
            parent = ensure_directory(destination, parts[:-1])
            fd = os.open(parent / parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL |
                         os.O_NOFOLLOW, 0o700 if expected["executable"] else 0o600)
            digest, count = hashlib.sha256(), 0
            stream = archive.extractfile(member)
            need(stream is not None, "TAR_STREAM")
            try:
                while True:
                    tick()
                    data = stream.read(CHUNK)
                    bump("tar_read_returned")
                    bump("tar_bytes_returned", len(data))
                    if not data:
                        break
                    count += len(data)
                    need(count <= member.size, "TAR_BODY_OVERSIZE")
                    digest.update(data)
                    written = 0
                    while written < len(data):
                        n = os.write(fd, memoryview(data)[written:])
                        bump("tar_write_returned")
                        bump("tar_bytes_written", n)
                        need(n > 0, "TAR_SHORT_WRITE")
                        written += n
                need(count == member.size, "TAR_SHORT_BODY")
                os.fsync(fd)
                bump("tar_file_fsync_returned")
            finally:
                stream.close()
                os.close(fd)
            extracted.append({"path": name, "kind": "file", "bytes": count,
                              "sha256": digest.hexdigest(), "executable": expected["executable"]})
        need(next(iterator, None) is None, "TAR_EXTRA_MEMBER")
    need(sum(x.get("bytes", 0) for x in extracted) == total, "TAR_EXTRACT_TOTAL")
    manifest = {"schema": "pft.rankone.python-extracted-source.v1",
                "archive": {"bytes": source_pin["bytes"], "sha256": source_pin["sha256"]},
                "member_count": len(extracted), "uncompressed_bytes": total, "members": extracted}
    RESULT["source_extract_manifest"] = write_new(
        root / "SOURCE_EXTRACT_MANIFEST.json", canonical(manifest), 8 << 20)
    fsync_dir(destination)
    RESULT["source_extract_inventory_complete"] = True

def verify(root, lock, objects, acquired_bytes, acquired_sha):
    manifest_raw, manifest_pin = read_file(root / "ACQUISITION_MANIFEST.json", 262144,
                                           {"bytes": acquired_bytes, "sha256": acquired_sha})
    manifest = parse(manifest_raw)
    expected = [{"id": o["id"], "relative": o["relative"], "bytes": o["bytes"],
                 "sha256": o["sha256"]} for o in objects]
    need(manifest["schema"] == "pft.rankone.acquired-objects.v1" and
         manifest["objects"] == expected and manifest["early_original_class_gate_passed"] is True,
         "ACQUISITION_MANIFEST")
    RESULT["acquisition_manifest"] = manifest_pin
    RESULT["objects_before"] = []
    for obj in objects:
        pin = hash_file(root / obj["relative"], {"bytes": obj["bytes"], "sha256": obj["sha256"]})
        RESULT["objects_before"].append({"id": obj["id"], **pin})
    class_pins(lock, root, objects[0])
    requirement_wheel = load_requirement_parser(root, lock)
    run_metadata_roster_controls()
    for wheel in lock["wheels"]:
        inspect_wheel(root, wheel)
    need(len(RESULT["wheel_checks"]) == 39 and all(r["validated"] for r in RESULT["wheel_checks"]),
         "WHEEL_VALIDATION_TOTAL")
    extract_python(root, lock["python_source"])
    RESULT["objects_after"] = []
    for obj in objects:
        pin = hash_file(root / obj["relative"], {"bytes": obj["bytes"], "sha256": obj["sha256"]})
        RESULT["objects_after"].append({"id": obj["id"], **pin})
    need(RESULT["objects_before"] == RESULT["objects_after"], "INPUT_CHANGED")
    RESULT["requirement_parser"]["module_origins_after"] = requirement_parser_origins(requirement_wheel)
    RESULT["requirement_parser"]["wheel_after"] = hash_file(requirement_wheel,
        RESULT["requirement_parser"]["wheel_before"])
    RESULT["original_class_gate_passed"] = True
    RESULT["all_declared_inputs_unchanged"] = True
    RESULT["actual_class_alias_resolution"] = "pending unchanged scientific pre-model gate"
    RESULT["build_install_and_import_readiness"] = False

def main():
    global STAGE, DEADLINE
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("acquire", "verify"), required=True)
    parser.add_argument("--task-root", required=True)
    parser.add_argument("--deadline", type=float, required=True)
    parser.add_argument("--lock-sha", required=True)
    parser.add_argument("--lock-bytes", type=int, required=True)
    parser.add_argument("--acquired-bytes", type=int)
    parser.add_argument("--acquired-sha")
    args = parser.parse_args()
    STAGE, DEADLINE = args.stage, args.deadline
    start, cpu = time.monotonic(), time.process_time()
    RESULT.update(stage=STAGE, runtime={"python": sys.version, "executable": sys.executable,
                                     "isolated": sys.flags.isolated, "no_site": sys.flags.no_site,
                                     "dont_write_bytecode": sys.dont_write_bytecode})
    root = Path(args.task_root)
    try:
        need(root.is_absolute() and root.name == ROOT_NAME and
             root.is_dir() and not root.is_symlink(), "TASK_ROOT")
        need(sys.platform == "linux" and sys.flags.isolated == 1 and
             sys.flags.no_site == 1 and sys.dont_write_bytecode, "WORKER_RUNTIME_FLAGS")
        lock_raw, lock_identity = read_file(SOURCE / "ENVIRONMENT_SUPPLY_LOCK_V1.json", 262144,
                                  {"bytes": args.lock_bytes, "sha256": args.lock_sha})
        lock = parse(lock_raw)
        RESULT["lock_identity"] = lock_identity
        objects = expected_objects(lock)
        if STAGE == "acquire":
            acquire(root, lock, objects)
        else:
            need(type(args.acquired_bytes) is int and args.acquired_bytes > 0 and
                 isinstance(args.acquired_sha, str), "ACQUISITION_RECEIPT_ARGUMENT")
            verify(root, lock, objects, args.acquired_bytes, args.acquired_sha)
        need(not RESULT["cleanup_errors"], "CLEANUP_ERRORS")
        tick()
        RESULT["completed"] = True
    except BaseException as error:
        failure(STAGE or "setup", error)
        RESULT["completed"] = False
    RESULT["compute_cutoff"] = {"elapsed_seconds": time.monotonic() - start,
                                "process_cpu_seconds": time.process_time() - cpu}
    RESULT["cost_scope"] = "Worker cutoff precedes final JSON/file/stdout; owning wait4 covers full worker."
    raw = canonical(RESULT)
    need(len(raw) <= RESULT_CAP, "RESULT_CAP")
    try:
        write_new(root / ("WORKER_" + STAGE.upper() + ".json"), raw, RESULT_CAP)
    except BaseException as error:
        failure("result_file_write", error)
        RESULT["completed"] = False
        raw = canonical(RESULT)
        need(len(raw) <= RESULT_CAP, "FINAL_RESULT_CAP")
    try:
        done = 0
        while done < len(raw):
            n = os.write(1, memoryview(raw)[done:])
            need(n > 0, "STDOUT_SHORT_WRITE")
            done += n
    except BaseException:
        return 1
    return 0 if RESULT["completed"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
