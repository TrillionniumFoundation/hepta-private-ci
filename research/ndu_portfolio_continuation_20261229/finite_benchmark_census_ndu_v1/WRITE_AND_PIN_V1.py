import hashlib, json, os, pathlib, stat, sys, time, traceback
LIMIT = 1048576
EXPECTED_ROOT = "/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229/finite_benchmark_census_ndu_source_v1"
data = json.loads(sys.stdin.buffer.read(LIMIT + 1))
root = pathlib.Path(data["root"])
if str(root) != EXPECTED_ROOT or len(data["pins"]) != 17 or len(data["docs"]) != 6:
    raise ValueError("fixed source-only package shape")

def encoded(value):
    if isinstance(value, str):
        return value.encode("utf-8")
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")

def identity(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > LIMIT:
        raise ValueError("bounded regular source/text only: " + str(path))
    raw = path.read_bytes()
    end = path.lstat()
    if (st.st_ino, st.st_size, st.st_mtime_ns) != (end.st_ino, end.st_size, end.st_mtime_ns):
        raise ValueError("source changed during read")
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def verify_pins():
    result = []
    for pin in data["pins"]:
        path = pathlib.Path(pin["path"])
        if path.suffix not in (".py", ".json", ".md", ".txt"):
            raise ValueError("source/text suffix only")
        got = identity(path)
        if got["bytes"] != pin["bytes"] or got["sha256"] != pin["sha256"]:
            raise ValueError("pinned source identity mismatch: " + str(path))
        result.append(dict(got, id=pin["id"], scope=pin["scope"]))
    return result

def put(name, value):
    if pathlib.PurePath(name).name != name or not name.endswith((".py", ".json", ".md")):
        raise ValueError("fixed direct source artifact")
    raw = encoded(value)
    if len(raw) > 131072:
        raise ValueError("bounded new source artifact")
    path = root / name
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(path, 0o600)
    return identity(path)

started = time.monotonic()
before = verify_pins()
split_pin = next(p for p in data["pins"] if p["id"] == "S11")
split_names = pathlib.Path(split_pin["path"]).read_text(encoding="utf-8").splitlines()
declared = data["docs"]["FINITE_INDEX_V1.json"]["rows"]
if len(split_names) != 30 or len(set(split_names)) != 30:
    raise ValueError("fixed split text")
if split_names != [row["capture_id"] for row in declared]:
    raise ValueError("declared index differs from original split text")
if any(row["index"] != i or row["weight"] != {"numerator": 1, "denominator": 30}
       for i, row in enumerate(declared)):
    raise ValueError("fixed order and rational weight fields")
root.mkdir(parents=True, exist_ok=False)
os.chmod(root, 0o700)
try:
    files = [put(name, value) for name, value in data["docs"].items()]
    files.append(put("SOURCE_PINS_V1.json", {
        "schema": "hepta.finite-census-source-pins.v1", "pins": data["pins"],
        "no_underlying_result_reexecution": True, "central_directory_scope": "metadata identity only"}))
    files.append(put("WRITE_AND_PIN_V1.py", data["writer"]))
    after = verify_pins()
    if before != after:
        raise ValueError("source pin changed during source writing")
    review = {
        "schema": "hepta.finite-census-source-identity-review.v1",
        "status": "SOURCE_ONLY_IDENTITY_AND_DOCUMENT_WRITE_COMPLETE",
        "before": before, "after": after, "all_pins_unchanged": True,
        "pinned_file_count": len(before), "fixed_index_count": len(split_names),
        "authored_files_before_receipt": files,
        "candidate_imports": 0, "media_reads": 0, "weight_loads": 0,
        "model_calls": 0, "native_calls": 0, "root_evaluations": 0,
        "statistical_computations": 0, "training_updates": 0,
        "identity_checks_not_mathematical_execution": True,
        "elapsed_source_write_seconds": time.monotonic() - started}
    files.append(put("IDENTITY_REVIEW_V1.json", review))
    freeze = put("SOURCE_FREEZE_V1.json", {
        "schema": "hepta.finite-benchmark-census-source-freeze.v1",
        "status": "SOURCE_ONLY", "authority": "DENY_ALL",
        "files": [{**f, "relative_path": pathlib.Path(f["path"]).name} for f in files],
        "external_pin_count": 17, "original_sources_modified": False,
        "scientific_execution_authorized": False})
    locations = put("SOURCE_LOCATIONS_V1.json", {
        "schema": "hepta.finite-benchmark-census-source-locations.v1",
        "files": [{**f, "relative_path": pathlib.Path(f["path"]).name} for f in files]})
    candidate = put("SOURCE_CANDIDATE_V1.json", {
        "schema": "hepta.finite-benchmark-census-candidate.v1",
        "status": "SOURCE_ONLY_READY_FOR_INDEPENDENT_REVIEW",
        "root": str(root), "freeze": freeze, "locations": locations,
        "paper": files[0], "protocol": files[1], "finite_index": files[2],
        "file_count_in_freeze": len(files), "basis_pin_count": len(before),
        "new_scientific_execution": False,
        "full_paper_independent_review": "pending",
        "formula_peer_scope": "FORMULA_PEER_SCOPE_V1.json",
        "execution_responsibility": "runtime only after separate source/input/transport/RUN gate"})
    print(json.dumps({"status": "SOURCE_ONLY_COMPLETE", "root": str(root),
        "files": files, "freeze": freeze, "locations": locations, "candidate": candidate,
        "unchanged_pins": len(before), "no_scientific_calls": True}, ensure_ascii=False))
except BaseException as primary:
    failure = {"status": "SOURCE_WRITE_FAILED", "error_type": type(primary).__name__,
        "error": str(primary)[:512], "traceback": traceback.format_exc()[-4096:],
        "no_scientific_calls": True}
    try:
        put("SOURCE_WRITE_FAILURE_V1.json", failure)
    except BaseException:
        pass
    raise
